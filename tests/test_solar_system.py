from __future__ import annotations

import re
import unittest
from itertools import combinations
from math import hypot, tau

from solar.base import FAST_FRAMES, INTRO_FRAMES
from solar.encode import rasterize_svg
from solar.planets.solar_system import ORRERY_SPECS, SolarSystemWallpaper, planet_position
from solar.svg import CANVAS_H, CANVAS_W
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
    # Luna, Io, Europa and Titan each have a separate set of eye gradients.
    for prefix in ("p3_m0", "p5_m3", "p5_m2", "p6_m0"):
      self.assertIn(f"{prefix}_eye_gal", references)

  def test_planets_stay_in_frame_and_clear_of_each_other(self) -> None:
    for frame in range(self.ss.loop_frames):
      phase = tau * frame / self.ss.loop_frames
      bodies = [planet_position(i, phase) for i in range(len(ORRERY_SPECS))]
      for x, y, r, _ in bodies:
        self.assertGreater(min(x, CANVAS_W - x, y, CANVAS_H - y), r, frame)
      # Transits across the Sun are intentional. Planet globes stay distinct.
      for (x, y, r, _), (u, v, s, _) in combinations(bodies, 2):
        self.assertGreater(hypot(x - u, y - v), r + s, frame)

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
