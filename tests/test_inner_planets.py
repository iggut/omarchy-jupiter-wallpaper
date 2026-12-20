from __future__ import annotations

import unittest

from solar.base import FAST_FRAMES, INTRO_FRAMES
from solar.catalog import get_wallpaper
from solar.encode import rasterize_svg
from solar.theme import list_themes, load_theme
from solar.verify import check_unique_svg_ids, verify_wallpaper

INNER = ("1-mercury", "2-venus", "3-earth", "4-mars")


class InnerPlanetsTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls) -> None:
    cls.catppuccin = load_theme("catppuccin")

  def test_all_inner_planets_are_production_and_verified(self) -> None:
    for stem in INNER:
      with self.subTest(planet=stem):
        wp = get_wallpaper(stem)
        self.assertEqual(wp.status, "production")
        check_unique_svg_ids(wp.scene(0, self.catppuccin), f"{stem} scene(0)")
        check_unique_svg_ids(wp.intro_frame(80, self.catppuccin), f"{stem} intro(80)")
        res = verify_wallpaper(wp, self.catppuccin, raster_width=320)
        self.assertTrue(res["unique_ids"])
        self.assertTrue(res["unwrapped_loop"])
        self.assertTrue(res["dual_clock"])
        self.assertTrue(res["intro_handoff"])
        self.assertNotEqual(wp.scene(0, self.catppuccin), wp.scene(FAST_FRAMES, self.catppuccin))
        self.assertEqual(wp.intro_frame(INTRO_FRAMES - 1, self.catppuccin), wp.scene(0, self.catppuccin))

  def test_inner_planets_render_distinctly_across_themes(self) -> None:
    available = set(list_themes())
    targets = [t for t in ("catppuccin", "tokyo-night", "gruvbox", "catppuccin-latte", "vantablack") if t in available]
    for stem in INNER:
      wp = get_wallpaper(stem)
      with self.subTest(planet=stem):
        rendered = {}
        for slug in targets:
          png = rasterize_svg(wp.scene(0, load_theme(slug)), width=320)
          self.assertTrue(png.startswith(b"\x89PNG"))
          rendered[slug] = png
        if len(rendered) > 1:
          self.assertEqual(len(set(rendered.values())), len(rendered))


if __name__ == "__main__":
  unittest.main()
