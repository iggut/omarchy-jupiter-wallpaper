from __future__ import annotations

import unittest

from solar.base import FAST_FRAMES, INTRO_FRAMES, LOOP_FRAMES
from solar.encode import rasterize_svg
from solar.planets.saturn import SaturnWallpaper
from solar.theme import list_themes, load_theme
from solar.verify import check_unique_svg_ids, verify_wallpaper


class SaturnTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls) -> None:
    cls.saturn = SaturnWallpaper()
    cls.catppuccin = load_theme("catppuccin")

  def test_status_is_production(self) -> None:
    self.assertEqual(self.saturn.status, "production")

  def test_unique_svg_ids_solo_intro_and_orrery(self) -> None:
    check_unique_svg_ids(self.saturn.scene(0, self.catppuccin), "saturn scene(0)")
    check_unique_svg_ids(self.saturn.intro_frame(80, self.catppuccin), "saturn intro(80)")
    orrery_body = self.saturn.render_body(0, 0, self.catppuccin, detail="orrery", id_prefix="p6_")
    check_unique_svg_ids(f"<svg>{orrery_body}</svg>".encode("utf-8"), "saturn orrery body")
    self.assertIn('id="p6_back_ring_rsh_flt"', orrery_body)
    self.assertIn('id="p6_front_ring_rsh_flt"', orrery_body)
    self.assertIn('id="p6_ball"', orrery_body)

  def test_unwrapped_loop_dual_clock_and_intro_handoff(self) -> None:
    res = verify_wallpaper(self.saturn, self.catppuccin, raster_width=320)
    self.assertTrue(res["unique_ids"])
    self.assertTrue(res["unwrapped_loop"])
    self.assertTrue(res["dual_clock"])
    self.assertTrue(res["intro_handoff"])
    self.assertNotEqual(
        self.saturn.scene(0, self.catppuccin),
        self.saturn.scene(FAST_FRAMES, self.catppuccin),
    )
    self.assertEqual(
        self.saturn.intro_frame(INTRO_FRAMES - 1, self.catppuccin),
        self.saturn.scene(0, self.catppuccin),
    )
    self.assertNotEqual(
        self.saturn.scene(0, self.catppuccin),
        self.saturn.scene(LOOP_FRAMES // 2, self.catppuccin),
    )

  def test_renders_distinctly_across_dark_light_and_monochrome_themes(self) -> None:
    available = set(list_themes())
    candidates = [
        t for t in ("catppuccin", "tokyo-night", "gruvbox", "catppuccin-latte", "rose-pine", "vantablack")
        if t in available
    ]
    self.assertGreaterEqual(len(candidates), 1)
    rendered = {}
    for slug in candidates:
      pal = load_theme(slug)
      png = rasterize_svg(self.saturn.scene(0, pal), width=320)
      self.assertTrue(png.startswith(b"\x89PNG"))
      rendered[slug] = png
    if len(rendered) > 1:
      self.assertEqual(len(set(rendered.values())), len(rendered))


if __name__ == "__main__":
  unittest.main()
