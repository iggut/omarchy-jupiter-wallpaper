from __future__ import annotations

import re
import subprocess as sp
import unittest
import xml.etree.ElementTree as ET
from math import cos, hypot, isqrt, radians, sin, tau
from pathlib import Path

from solar.backdrop import OUTER_ASTRO_MIN_R, render_inner_astrolabe, render_outer_backdrop, render_outer_backdrop_svg
from solar.base import FPS, INTRO_FPS, INTRO_FRAMES
from solar.catalog import get_wallpaper, list_wallpapers
from solar.geometry import View
from solar.nebula import FLOW_FRAMES, current
from solar.planets.solar_system import STARS, _orbits, _stardust, _stars
from solar.raster import rasterize_svg_png, render_svg_raw_bgr0
from solar.svg import MEDALLION_CX, MEDALLION_CY, SvgIds, wind
from solar.theme import hex_to_rgb, list_themes, load_theme

BACKDROP_PY = Path(__file__).resolve().parent.parent / "solar" / "backdrop.py"


class BackdropTests(unittest.TestCase):
  def test_no_hardcoded_hex_or_globe_outline_stroke(self) -> None:
    src = "".join(BACKDROP_PY.with_name(name).read_text(encoding="utf-8")
                  for name in ("backdrop.py", "sky.py", "nebula.py"))
    self.assertIsNone(re.search(r"#[0-9a-fA-F]{6}", src))
    self.assertNotIn('stroke-width="4" stroke-opacity=".78"', src)

  def test_star_positions_are_fixed_while_rays_breathe(self):
    p = load_theme("catppuccin")
    for wp in list_wallpapers():
      with self.subTest(wallpaper=wp.slug):
        def sky(t):
          if wp.index == 9:
            return _stars(tau*t, p, None)
          return wp.render_stars(t*wp.fast_frames, p)

        anchors = STARS if wp.index == 9 else wp.stars
        first, later = sky(0), sky(.25)
        self.assertNotEqual(first, later)
        self.assertEqual(first, sky(1))
        for art in (first, later):
          transforms = re.findall(r'translate\(([^)]+)\) scale\(([^)]+)\)', art)
          self.assertEqual(len(transforms), len(anchors))
          for (xy, scale), (x, y, radius) in zip(transforms, anchors):
            self.assertEqual(tuple(map(float, xy.split())), (x, y))
            self.assertLessEqual(float(scale), radius)
          # Individual object opacity can allocate a 4K layer per pinprick.
          self.assertNotRegex(art, r'<(?:circle|path|use) [^>]* opacity=')

  def test_gas_flows_with_the_scene_clock_through_the_wrap(self):
    p = load_theme("catppuccin")
    for wp in list_wallpapers():
      with self.subTest(planet=wp.slug):
        def sky(frame):
          if wp.index == 9:
            return _stardust(p, "ss_", 1, frame)
          return render_outer_backdrop(wp, p, frame=frame)

        self.assertEqual(wp.loop_frames % FLOW_FRAMES, 0)
        still, moving = sky(0), sky(91.5)
        self.assertNotEqual(moving, still)
        self.assertEqual(sky(FLOW_FRAMES), still)
        self.assertEqual(sky(wp.loop_frames + 91.5), moving)
        self.assertEqual(sky(-.5), sky(wp.loop_frames - .5))
        self.assertTrue(moving.encode() in wp.scene(91.5, p), "scene uses a different sky phase")
        approach = wp.intro_frame(INTRO_FRAMES - 2, p)
        self.assertTrue(sky(-FPS/INTRO_FPS).encode() in approach, "intro does not lead into phase zero")

  def test_clouds_cross_the_seam_at_a_continuous_faint_drift(self):
    for tilt in (None, -16., 164.):
      for x, y in ((610, 12), (560, 120), (450, -155)):
        def shift(f):
          move = current(f, arm_angle=tilt)
          u, v = move(x, y) if move else (x, y)
          return u - x, v - y

        left, right = shift(-1), shift(1)
        self.assertGreater(hypot(*right), .01)
        self.assertLess(hypot(left[0]+right[0], left[1]+right[1]), .003)
        # Spot-check the entire cycle, including the return to the unwarped art.
        last = shift(0)
        for i in range(1, FLOW_FRAMES+1):
          u, v = shift(i)
          self.assertLess(hypot(u-last[0], v-last[1]), .15)
          last = u, v

  def test_dust_screen_follows_the_intro_and_loop(self):
    p = load_theme("catppuccin")
    for wp in list_wallpapers():
      with self.subTest(wallpaper=wp.slug):
        def paint(reveal):
          if wp.index == 9:
            return _stardust(p, "test_", reveal)
          return render_outer_backdrop(wp, p, ids=SvgIds("test_"), anim={"dust": reveal})

        self.assertNotIn("dust_screen", paint(0))
        for stage in (.55, 1.):
          root = ET.fromstring(f"<svg>{paint(stage)}</svg>")
          self.assertIsNotNone(root.find('.//pattern[@id="test_dust_screen"]'))
          shaded = root.findall('.//path[@fill="url(#test_dust_screen)"]')
          self.assertTrue(shaded)
          self.assertTrue(all(float(path.get("fill-opacity")) < .3 for path in shaded))

  def test_overview_nebula_reveals_both_ends_on_a_fixed_screen(self):
    for theme in ("catppuccin", "catppuccin-latte"):
      if theme not in list_themes():
        continue
      with self.subTest(theme=theme):
        p = load_theme(theme)
        self.assertEqual(_stardust(p, "test_", 0), "")
        growing, full = (_stardust(p, "test_", t) for t in (.5, 1.))
        a, b = (ET.fromstring(f"<svg>{art}</svg>") for art in (growing, full))
        self.assertEqual(ET.tostring(a.find("pattern")), ET.tostring(b.find("pattern")))
        filaments = './/path[@fill="url(#test_filament)"]'
        self.assertTrue(b.findall(filaments))
        self.assertNotEqual([e.get("d") for e in a.findall(filaments)],
                            [e.get("d") for e in b.findall(filaments)])

        # Sample just the dust layer so neither stars nor planets can mask a gap.
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="480" height="270" viewBox="0 0 1920 1080">'
               f'<rect width="1920" height="1080" fill="{p.void}"/>{full}</svg>')
        pixels = render_svg_raw_bgr0(svg.encode(), 480, 270)
        void = hex_to_rgb(p.void)[::-1]

        def contrast(x, y):
          start = (480*y + x)*4
          return max(abs(pixels[start+i] - c) for i, c in enumerate(void))

        for x, y in ((0, 0), (432, 0), (0, 243), (432, 243)):
          self.assertLessEqual(max(contrast(u, v) for u in range(x, x+48) for v in range(y, y+27)), 1)
        for x, y in ((85, 170), (355, 70)):
          samples = [contrast(u, v) for u in range(x, x+40) for v in range(y, y+30)]
          self.assertGreater(sum(v > 12 for v in samples), len(samples) // 2)

  def test_nebula_folds_stay_put_behind_the_revealing_tip(self):
    p = load_theme("catppuccin")

    def brush(width, shadow, reveal=1., reverse=False):
      knots = [(12 + 76*i, 50, width if 0 < i < 6 else 0) for i in range(7)]
      return wind(knots, p.sky_start, .5, 3.2, reveal=reveal, reverse=reverse,
                  screen=p.cut_shadow, light=p.cut_highlight, fold_shadow=shadow)

    # Fine wisps retain the original brush. Only broad streams have room
    # for a shaded fold, and revealing more of one must not move its curls.
    self.assertEqual(brush(7, p.ink), brush(7, ""))
    full = brush(28, p.ink)
    self.assertNotEqual(full, brush(28, ""))

    def pixels(art, left):
      svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100" '
             f'viewBox="{left} 0 200 100">{art}</svg>')
      return render_svg_raw_bgr0(svg.encode(), 200, 100)

    for reverse, left in ((False, 0), (True, 280)):
      partial = brush(28, p.ink, .78, reverse)
      self.assertNotEqual(partial, full)
      # Cairo can round a few edge pixels differently on a longer path.
      a, b = pixels(partial, left), pixels(full, left)
      self.assertLess(sum(abs(x-y) for x, y in zip(a, b)) / len(a), .01)

  def test_portrait_nebulae_keep_faint_shadows_and_a_fixed_dot_grid(self):
    p = load_theme("catppuccin")
    for wp in list_wallpapers()[:8]:
      with self.subTest(planet=wp.slug):
        def folds(reveal):
          art = render_outer_backdrop(wp, p, anim={"dust": reveal})
          root = ET.fromstring(f"<svg>{art}</svg>")
          screen = root.find('.//pattern[@id="bg_dust_screen"]')
          self.assertEqual(screen.get("patternUnits"), "userSpaceOnUse")
          shadows = []
          for group in root.iter("g"):
            for prev, mark in zip(group, group[1:]):
              if mark.get("fill") == "url(#bg_dust_screen)":
                self.assertEqual(prev.get("fill"), p.ink)
                self.assertLessEqual(float(prev.get("fill-opacity")), .20)
                shadows.append(prev.get("d"))
          self.assertTrue(shadows)
          return ET.tostring(screen), shadows

        growing, settled = folds(.6), folds(1.)
        self.assertEqual(growing[0], settled[0])
        self.assertNotEqual(growing[1], settled[1])

  def test_portrait_clouds_keep_clear_of_the_camera_blend_during_reveal(self):
    p = load_theme("catppuccin")
    void = bytes(reversed(hex_to_rgb(p.void)))
    for wp in list_wallpapers()[:8]:
      for frame in (47, 90, 118):
        with self.subTest(planet=wp.slug, frame=frame):
          art = render_outer_backdrop(wp, p, ids=SvgIds("sky_"), anim=wp.intro_params(frame),
                                      frame=(frame + 1 - INTRO_FRAMES) * FPS / INTRO_FPS)
          root = ET.fromstring(f"<svg>{art}</svg>")
          edges = []
          for side in ("l", "r"):
            marks = root.findall(f'.//path[@fill="url(#sky_wind_{side}_filament)"]')
            self.assertTrue(marks)
            self.assertTrue(all(float(m.get("fill-opacity")) <= .3 for m in marks))
            edges.append(marks[0].get("d"))
          self.assertNotEqual(*edges)

          # The live camera blends across the outer rim of the animated crop.
          # Even as the tips grow, no gas or ink may pass through that band.
          svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080" width="960" height="540">'
                 f'<rect width="1920" height="1080" fill="{p.void}"/>{art}</svg>')
          pixels = render_svg_raw_bgr0(svg.encode(), 960, 540)
          # Check every pixel entirely inside the gap. A pixel straddling
          # its outer boundary can also sample the faint orbit just beyond it.
          r = int(OUTER_ASTRO_MIN_R / 2)
          cx, cy = MEDALLION_CX // 2, MEDALLION_CY // 2
          for y in range(cy-r, cy+r):
            dy = max(abs(y-cy), abs(y+1-cy))
            half = isqrt(r*r - dy*dy)
            start = (960*y + cx-half)*4
            for channel, color in enumerate(void):
              self.assertEqual(pixels[start+channel:start+8*half:4], bytes([color]) * (2*half))

  def test_orbit_lines_share_a_faint_stationary_screen(self):
    themes = ["catppuccin"]
    if "catppuccin-latte" in list_themes():
      themes.append("catppuccin-latte")
    for theme in themes:
      p = load_theme(theme)
      self.assertEqual(_orbits(0, p, [0.] * 8), "")
      self.assertEqual(_orbits(0, p), _orbits(tau, p))
      for wp in list_wallpapers():
        with self.subTest(theme=theme, planet=wp.slug):
          if wp.index == 9:
            art = _orbits(.37, p)
            prefix = "ss_"
          else:
            prefix = "portrait_"
            art = render_outer_backdrop(wp, p, ids=SvgIds(prefix))
          root = ET.fromstring(f"<svg>{art}</svg>")
          screen_id = prefix + "orbit_screen"
          screen = root.find(f'.//pattern[@id="{screen_id}"]')
          self.assertIsNotNone(screen)
          self.assertEqual(screen.get("patternUnits"), "userSpaceOnUse")
          dots = root.findall(f'.//path[@fill="url(#{screen_id})"]')
          # Four arcs per planet in the overview, six per portrait arm.
          self.assertEqual(len(dots), 8 * 4 if wp.index == 9 else 2 * 6)
          self.assertTrue(all(0 < float(mark.get("fill-opacity")) <= .25 for mark in dots))
          if wp.index == 9:
            # Keep both the wake and the permanent guide faint.
            for mark in root.iter("path"):
              self.assertLessEqual(float(mark.get("fill-opacity", "1")), .25)

  def test_outer_backdrop_keeps_strict_void_moat(self) -> None:
    available = set(list_themes())
    themes = [load_theme(t) for t in ("catppuccin", "catppuccin-latte") if t in available]
    if not themes:
      themes = [load_theme("catppuccin")]
    # Check at 960x540 (0.5x SVG units: medallion center (480, 270), moat r < 200 px).
    w, h = 960, 540
    cx, cy = MEDALLION_CX // 2, MEDALLION_CY // 2
    for pal in themes:
      vr, vg, vb = hex_to_rgb(pal.void)
      for wp in list_wallpapers()[:8]:
        with self.subTest(planet=wp.slug, theme=pal.slug):
          svg = render_outer_backdrop_svg(wp, pal, frame=FLOW_FRAMES/2)
          png = rasterize_svg_png(svg, width=w)
          raw = sp.check_output(
              [
                  "ffmpeg", "-v", "error",
                  "-f", "image2pipe", "-c:v", "png", "-i", "-",
                  "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
              ],
              input=png,
          )
          self.assertEqual(len(raw), w * h * 3)
          # Every pixel inside r < 199 (SVG r < 398) must remain pure palette.void.
          for y in range(cy - 198, cy + 199, 3):
            for x in range(cx - 198, cx + 199, 3):
              if hypot(x - cx, y - cy) < 198.0:
                idx = (y * w + x) * 3
                r, g, b = raw[idx], raw[idx + 1], raw[idx + 2]
                self.assertLessEqual(
                    max(abs(r - vr), abs(g - vg), abs(b - vb)),
                    1,
                    f"{wp.slug} ({pal.slug}) leaked into moat at SVG ({x*2}, {y*2}): {(r, g, b)} vs {(vr, vg, vb)}",
                )
          # Like the overview, leave open corners with the arms on the
          # lower left / upper right. Sample areas so a star can't pass as dust.
          def coverage(x0, y0):
            count = 0
            for y in range(y0, y0 + 90, 3):
              for x in range(x0, x0 + 120, 3):
                idx = (y * w + x) * 3
                r, g, b = raw[idx:idx+3]
                count += max(abs(r - vr), abs(g - vg), abs(b - vb)) > 12
            return count / (30 * 40)

          self.assertLess(coverage(0, 0), .04)
          self.assertLess(coverage(840, 450), .04)
          self.assertGreater(coverage(132, 305), .24)
          self.assertGreater(coverage(708, 145), .24)
          # All 4 canvas edges must remain pure palette.void (no clamp-to-edge streaks in live camera).
          for x in range(w):
            for y in (0, h - 1):
              r, g, b = raw[(y * w + x) * 3 : (y * w + x) * 3 + 3]
              self.assertLessEqual(max(abs(r - vr), abs(g - vg), abs(b - vb)), 1,
                                   f"{wp.slug} ({pal.slug}) touched top/bottom border at ({x}, {y})")
          for y in range(h):
            for x in (0, w - 1):
              r, g, b = raw[(y * w + x) * 3 : (y * w + x) * 3 + 3]
              self.assertLessEqual(max(abs(r - vr), abs(g - vg), abs(b - vb)), 1,
                                   f"{wp.slug} ({pal.slug}) touched left/right border at ({x}, {y})")

  def test_live_solar_compass_tracks_sun_and_repeats_at_loop(self) -> None:
    pal = load_theme("catppuccin")
    jupiter = get_wallpaper("5-jupiter")
    s0 = jupiter.scene(0, pal).decode("utf-8")
    s_mid = jupiter.scene(jupiter.loop_frames // 2, pal).decode("utf-8")
    s_end = jupiter.scene(jupiter.loop_frames, pal).decode("utf-8")
    self.assertNotEqual(s0, s_mid)
    self.assertEqual(s0, s_end)

    for frame in (0, 576, 1152):
      sun = View.at_frame(jupiter, frame).sun()
      screen_sun_deg = sun.angle + jupiter.axial_tilt_deg
      bx = MEDALLION_CX + 356.0 * cos(radians(screen_sun_deg))
      by = MEDALLION_CY + 356.0 * sin(radians(screen_sun_deg))
      scene = jupiter.scene(frame, pal).decode("utf-8")
      self.assertIn(f'cx="{bx:.2f}" cy="{by:.2f}" r="4.8"', scene)

  def test_frame_shading_moves_under_a_fixed_screen(self):
    p = load_theme("catppuccin")
    for wp in list_wallpapers()[:8]:
      with self.subTest(planet=wp.slug):
        def frame(angle, reveal):
          art = render_inner_astrolabe(wp, p, angle, 0, ids=SvgIds("test_"),
                                       anim={"sky": 1, "astro": 1, "compass": reveal})
          return ET.fromstring(f"<svg>{art}</svg>")

        before = frame(0, 0)
        self.assertIsNone(before.find('.//circle[@r="4.8"]'))
        screen = before.find('.//pattern[@id="test_frame_screen"]')
        self.assertEqual(screen.get("patternUnits"), "userSpaceOnUse")
        # The two shaded edges precede the compass, which adds a third.
        dotted = './/path[@fill="url(#test_frame_screen)"]'
        self.assertEqual(len(before.findall(dotted)), 2)
        for angle, reveal in ((35, .5), (215, 1)):
          art = frame(angle, reveal)
          self.assertEqual(ET.tostring(screen), ET.tostring(art.find(".//pattern")))
          paths = art.findall(dotted)
          self.assertEqual(len(paths), 3)
          self.assertNotEqual(paths[0].get("d"), before.find(dotted).get("d"))
          self.assertTrue(all(float(mark.get("fill-opacity")) <= .30 for mark in paths))
          for size, side in (("4.8", 1), ("5.2", -1)):
            marker = art.find(f'.//circle[@r="{size}"]')
            self.assertAlmostEqual(float(marker.get("cx")), MEDALLION_CX + side*356*cos(radians(angle)), places=2)
            self.assertAlmostEqual(float(marker.get("cy")), MEDALLION_CY + side*356*sin(radians(angle)), places=2)

  def test_frame_highlight_faces_the_sun_and_clears_the_camera_blend(self):
    wp = get_wallpaper("earth")
    p = load_theme("catppuccin")
    for angle, sun_side in ((0, 1), (180, -1)):
      art = render_inner_astrolabe(wp, p, angle, 0)
      svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="560 140 800 800" width="800" height="800">'
             f'<rect x="560" y="140" width="800" height="800" fill="{p.void}"/>{art}</svg>')
      pixels = render_svg_raw_bgr0(svg.encode(), 800, 800)

      def pixel(x, y):
        i = (y * 800 + x) * 4
        return pixels[i:i+3]

      # Compare the raised lip on the two sides, just outside the ink border.
      lit = pixel(int(400 + sun_side * 311.5), 400)
      shade = pixel(int(400 - sun_side * 311.5), 400)
      self.assertGreater(sum(lit), sum(shade))
      void = bytes(reversed(hex_to_rgb(p.void)))
      for deg in range(360):
        a = radians(deg)
        for r in (396, 398, 399):
          self.assertEqual(pixel(int(400 + r*cos(a)), int(400 + r*sin(a))), void)

  def test_uranus_uses_sideways_pole_pins_and_exact_sun_angle(self) -> None:
    pal = load_theme("catppuccin")
    uranus = get_wallpaper("7-uranus")
    frame = 384
    scene = uranus.scene(frame, pal).decode("utf-8")
    # Uranus sideways poles at 82 ± 90 = -8° and 172°
    tx = MEDALLION_CX + 381.0 * cos(radians(-8.0))
    ty = MEDALLION_CY + 381.0 * sin(radians(-8.0))
    self.assertIn(f'cx="{tx:.2f}" cy="{ty:.2f}" r="3.0"', scene)
    # Solar compass still follows exact live screen sun direction (axial_tilt_deg = 0).
    sun = View.at_frame(uranus, frame).sun()
    bx = MEDALLION_CX + 356.0 * cos(radians(sun.angle + uranus.axial_tilt_deg))
    by = MEDALLION_CY + 356.0 * sin(radians(sun.angle + uranus.axial_tilt_deg))
    self.assertIn(f'cx="{bx:.2f}" cy="{by:.2f}" r="4.8"', scene)


if __name__ == "__main__":
  unittest.main()
