from math import atan2, dist, hypot, remainder, tau
from importlib import import_module
import unittest

from solar.base import RADIUS
from solar.geometry import SYSTEM_FRAMES, View
from solar.lighting import Sun, _planet_light, moon_light
from solar.catalog import list_wallpapers
from solar.orbits import orbital_phase, positions, SCALES, TRACKS
from solar.planets.saturn import OBLATE as SATURN_OBLATE, RING_RY_RATIO
from solar.planets.uranus import RING_RY_RATIO as URANUS_RING_RY, URANUS_RING_BANDS
from solar.planets.solar_system import MOONS, ORRERY_SPECS, _moons, _planet, planet_position
from solar.theme import load_theme


class EclipseTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    cls.palette = load_theme("catppuccin")

  def test_sunward_moon_casts_shadow_and_opposite_moon_goes_dark(self):
    sun = Sun(0, 1)
    shadow, coverage = sun.eclipse(0, 0, 320, 24, self.palette.ink)
    self.assertIn("<path", shadow)
    self.assertEqual(coverage, 0)
    self.assertEqual(sun.eclipse(0, 0, -320, 24, self.palette.ink), ("", 1))
    self.assertEqual(sun.eclipse(260, 0, 320, 24, self.palette.ink), ("", 0))
    self.assertEqual(Sun(0, -1).eclipse(0, 0, -320, 24, self.palette.ink), ("", 0))

  def test_penumbra_arrives_before_geometric_contact(self):
    sun = Sun(0, 1)
    def layers(offset):
      return sun.eclipse(RADIUS+offset, 0, 330, 30, self.palette.ink)[0].count("<path")
    self.assertEqual(layers(36), 0)
    self.assertGreater(layers(31), 0)
    self.assertLess(layers(31), layers(15))
    self.assertLess(layers(15), layers(-60))

  def test_inner_tracks_move_faster_and_close_exactly(self):
    for planet in list_wallpapers()[2:8]:
      with self.subTest(planet=planet.slug):
        tracks = TRACKS[planet.slug]
        self.assertEqual(len(tracks), planet.companion_count)
        self.assertEqual(len({t.radius for t in tracks}), len(tracks))
        rates = [abs(t.turns) for t in sorted(tracks, key=lambda t: t.radius)]
        self.assertTrue(all(a > b > 0 for a, b in zip(rates, rates[1:])))
        # Measure winding on the rendered trajectories, including precession.
        start = positions(planet, 0)
        before = start
        winding = [0.] * len(start)
        for k in range(1, planet.moon_frames+1):
          after = positions(planet, orbital_phase(planet, k))
          for i, ((x, y, _), (u, v, z)) in enumerate(zip(before, after, strict=True)):
            self.assertAlmostEqual(hypot(u, v, z), tracks[i].radius)
            winding[i] += remainder(atan2(v, u) - atan2(y, x), tau)
          before = after
        for i, track in enumerate(tracks):
          self.assertLess(dist(start[i], before[i]), 1e-9)
          self.assertAlmostEqual(winding[i]/tau, track.turns)

  def test_partial_eclipse_changes_continuously_across_limb(self):
    sun = Sun(0, 1)
    fractions = [sun.eclipse(RADIUS+x, 0, -350, 30, self.palette.ink)[1]
                 for x in range(-30, 31)]
    self.assertEqual((fractions[0], fractions[-1]), (1, 0))
    self.assertTrue(all(0 < a-b < .03 for a, b in zip(fractions, fractions[1:])))

  def test_saturn_shadows_follow_sun_on_both_surfaces(self):
    def shadows(angle):
      return Sun(angle, .35).ring_shadows(RING_RY_RATIO, 1, self.palette.ink, oblate=SATURN_OBLATE)
    globe, rings = shadows(-60)
    other_globe, other_rings = shadows(120)
    self.assertIn("<path", globe)
    self.assertIn("<path", rings)
    self.assertNotEqual(globe, other_globe)
    self.assertNotEqual(rings, other_rings)
    self.assertEqual(Sun(0, 0).ring_shadows(RING_RY_RATIO, 0, self.palette.ink), ("", ""))
    # Oblateness adjusts the umbra out of plane and leaves equinox unchanged.
    sun_oblique = Sun(-60, .35)
    self.assertNotEqual(
        sun_oblique.ring_umbra_d(RING_RY_RATIO, 1, oblate=SATURN_OBLATE),
        sun_oblique.ring_umbra_d(RING_RY_RATIO, 1, oblate=1.0),
    )
    # Place the Sun exactly in Saturn's ring plane so det == 0.
    sun_eq = Sun(0, 0)
    self.assertEqual(
        sun_eq.ring_umbra_d(RING_RY_RATIO, 1, oblate=SATURN_OBLATE),
        sun_eq.ring_umbra_d(RING_RY_RATIO, 1, oblate=1.0),
    )
    saturn = list_wallpapers()[5]
    for frame in (576, 1152, 1728):
      with self.subTest(frame=frame):
        sun = View.at_frame(saturn, frame).sun()
        umbra_d = sun.ring_umbra_d(RING_RY_RATIO, 1.0, oblate=SATURN_OBLATE)
        solo = saturn.scene(frame, self.palette).decode()
        body = _planet(5, tau*frame/SYSTEM_FRAMES, frame % 192, frame, self.palette, None)[0][1]
        self.assertIn(umbra_d, solo)
        self.assertIn(umbra_d, body)
        for clip_name in ("front_ring_lit", "front_ring_clip", "back_ring_lit", "back_ring_clip"):
          self.assertIn(f'id="{clip_name}"', solo)
          self.assertIn(f'id="p6_{clip_name}"', body)
        self.assertNotIn(f'<path fill="{self.palette.ink}" fill-opacity="0.81"', solo)
        self.assertNotIn(f'<path fill="{self.palette.ink}" fill-opacity="0.81"', body)

  def test_solo_orbits_clear_each_other_and_exhibit_both_eclipses(self):
    for planet in list_wallpapers()[2:8]:
      with self.subTest(planet=planet.slug):
        module = import_module(type(planet).__module__)
        poses = (module.MOON_POS,) if planet.slug == "earth" else module.MOONS
        scale = SCALES[planet.slug]
        # At the nodes, rings and moon tracks cross the same sky axis.
        # Keep the entire moon outside the outermost ring in 3D.
        extent = {"saturn": 392, "uranus": 326}.get(planet.slug, RADIUS)
        for pose, point in zip(poses, positions(planet, 0), strict=True):
          self.assertGreater(hypot(*point) - pose[2]/scale, extent)
        # Bound travel to the nearest sample, including rotation of the
        # orbital plane. Clear padded discs guarantee clearance between samples.
        samples = planet.moon_frames*8
        padded = []
        for pose, track in zip(poses, TRACKS[planet.slug], strict=True):
          rate = abs(track.turns)
          for k, (rc, tc, rs, ts) in enumerate(track.precession, 1):
            rate += k*(hypot(rc, rs) + hypot(tc, ts))
          padded.append(pose[2] + scale*track.radius*rate*tau/(2*samples))

        transit = eclipsed = False
        for k in range(samples):
          phase = tau*k/samples
          points = positions(planet, phase)
          for i, (x, y, z) in enumerate(points):
            self.assertLess(hypot(x, y)*scale + padded[i], 308)
            for j, (u, v, _) in enumerate(points[:i]):
              self.assertGreater(hypot(x-u, y-v)*scale, padded[i] + padded[j])
            if k % 64 == 0:
              radius = poses[i][2]
              sun = View.at_frame(planet, k/8).sun()
              shadow, coverage = sun.eclipse(x, y, z, radius/scale, self.palette.ink)
              transit |= bool(shadow)
              eclipsed |= coverage > .95 and hypot(x, y) > RADIUS
        self.assertTrue(transit)
        self.assertTrue(eclipsed)

  def test_solo_and_system_share_the_same_sun(self):
    for idx, (planet, *_) in enumerate(ORRERY_SPECS):
      with self.subTest(planet=planet.slug):
        self.assertEqual(SYSTEM_FRAMES % planet.loop_frames, 0)
        for frame in range(SYSTEM_FRAMES):
          x, y, r, z = planet_position(idx, tau*frame/SYSTEM_FRAMES)
          expected = View(x, y, r/RADIUS, z, planet.axial_tilt_deg).sun()
          actual = View.at_frame(planet, frame % planet.loop_frames).sun()
          self.assertAlmostEqual(actual.elevation, expected.elevation)
          self.assertAlmostEqual(remainder(actual.angle-expected.angle, 360), 0)
        frame = 1754
        solo = planet.scene(frame, self.palette).decode()
        body = _planet(idx, tau*frame/SYSTEM_FRAMES, frame % 192, frame, self.palette, None)[0][1]
        sun = View.at_frame(planet, frame).sun()
        self.assertTrue(_planet_light(sun.angle, sun.elevation, self.palette, steps=64) in solo)
        self.assertTrue(_planet_light(sun.angle, sun.elevation, self.palette, steps=28) in body)
        if planet.slug == "saturn":
          umbra_d = sun.ring_umbra_d(RING_RY_RATIO, 1.0, oblate=SATURN_OBLATE)
          self.assertIn(umbra_d, solo)
          self.assertIn(umbra_d, body)
          g_hero, _ = sun.ring_shadows(RING_RY_RATIO, 1, self.palette.ink, steps=240)
          g_orr, _ = sun.ring_shadows(RING_RY_RATIO, 1, self.palette.ink, steps=120)
          if g_hero:
            self.assertIn(g_hero, solo)
          if g_orr:
            self.assertIn(g_orr, body)

  def test_inner_planets_use_centered_portraits(self):
    for planet in list_wallpapers()[:2]:
      svg = planet.scene(0, self.palette).decode()
      self.assertIn('translate(960 540.000) rotate(', svg)
      self.assertIn(f'scale({SCALES[planet.slug]})', svg)

  def test_uranus_ring_shadows_follow_sun_and_clip_cleanly(self):
    def shadows(angle):
      return Sun(angle, .35).ring_shadows(
          URANUS_RING_RY, 1, self.palette.ink, bands=URANUS_RING_BANDS, max_r=360
      )
    globe, rings = shadows(-60)
    other_globe, other_rings = shadows(120)
    self.assertIn("<path", globe)
    self.assertIn("<path", rings)
    self.assertNotEqual(globe, other_globe)
    self.assertNotEqual(rings, other_rings)
    self.assertEqual(
        Sun(0, 0).ring_shadows(URANUS_RING_RY, 0, self.palette.ink, bands=URANUS_RING_BANDS, max_r=360),
        ("", ""),
    )
    # Near-equinox grazing light produces zero unfeathered terminator blob.
    eq_globe, _ = Sun(90, 0.0).ring_shadows(
        URANUS_RING_RY, 1, self.palette.ink, bands=URANUS_RING_BANDS, max_r=360
    )
    self.assertEqual(eq_globe, "")
    # Verify solo Uranus and orrery Uranus agree on ring shadow geometry.
    uranus = list_wallpapers()[6]
    for frame in (384, 1152):
      with self.subTest(frame=frame):
        sun = View.at_frame(uranus, frame).sun()
        rsun = Sun(sun.angle - 82.0, sun.elevation)
        umbra_d = rsun.ring_umbra_d(URANUS_RING_RY, 1.0, max_r=360)
        solo = uranus.scene(frame, self.palette).decode()
        body = _planet(6, tau*frame/SYSTEM_FRAMES, frame % 192, frame, self.palette, None)[0][1]
        self.assertIn(umbra_d, solo)
        self.assertIn(umbra_d, body)
        g_hero, _ = rsun.ring_shadows(URANUS_RING_RY, 1.0, self.palette.ink, bands=URANUS_RING_BANDS, max_r=360, steps=180)
        g_orr, _ = rsun.ring_shadows(URANUS_RING_RY, 1.0, self.palette.ink, bands=URANUS_RING_BANDS, max_r=360, steps=90)
        if g_hero:
          self.assertIn(g_hero, solo)
        if g_orr:
          self.assertIn(g_orr, body)

  def test_orrery_exposes_shadow_and_eclipsed_portrait(self):
    for idx, moon, transit, eclipse in (
        (2, 0, 0, 1096), (3, 1, 621, 82), (4, 3, 0, 57), (4, 8, 87, 560),
        (5, 7, 8, 334), (6, 5, 144, 291), (7, 0, 43, 707),
    ):
      planet = ORRERY_SPECS[idx][0]
      self.assertIn(planet.slug, MOONS)
      def layers(frame):
        x, y, radius, z = planet_position(idx, tau*frame/2304)
        return _moons(planet, self.palette, frame % 192, orbital_phase(planet, frame), (x, y, radius/RADIUS, z))
      shadows = layers(transit)[1]
      self.assertTrue("<path" in shadows)
      self.assertTrue(shadows in planet.scene(transit, self.palette).decode())
      portraits, _ = layers(eclipse)
      point = positions(planet, orbital_phase(planet, eclipse))[moon]
      light = moon_light(View.at_frame(planet, eclipse).sun(point), 1, self.palette)
      self.assertTrue(light in portraits[moon][1])
      self.assertTrue(light in planet.scene(eclipse, self.palette).decode())
