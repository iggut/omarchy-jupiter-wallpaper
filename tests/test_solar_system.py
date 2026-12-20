from __future__ import annotations

import unittest

from solar.base import FAST_FRAMES, INTRO_FRAMES
from solar.encode import rasterize_svg
from solar.planets.solar_system import SolarSystemWallpaper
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
