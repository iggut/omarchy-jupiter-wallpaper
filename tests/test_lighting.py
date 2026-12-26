from __future__ import annotations

import subprocess as sp
import unittest
from importlib import import_module
from math import atan2, cos, degrees, dist, hypot, radians, remainder, sin, tau

from solar.base import FAST_FRAMES, RADIUS
from solar.catalog import list_wallpapers
from solar.geometry import SYSTEM_FRAMES, View
from solar.lighting import Sun, _planet_light, moon_light, render_planet_lighting, sunlit_rim_svg
from solar.orbits import SCALES, TRACKS, orbital_phase, positions
from solar.planets.saturn import OBLATE as SATURN_OBLATE, RING_RY_RATIO, SATURN_RING_SHADOW_BANDS
from solar.planets.solar_system import MOONS, ORRERY_SPECS, _moons, _planet, planet_position
from solar.planets.uranus import RING_RY_RATIO as URANUS_RING_RY, URANUS_RING_BANDS
from solar.raster import rasterize_svg_png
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
      self.assertIn('translate(960 540.000) rotate(', svg)
      self.assertIn(f'scale({SCALES[planet.slug]})', svg)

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


if __name__ == "__main__":
  unittest.main()
