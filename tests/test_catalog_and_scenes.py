from __future__ import annotations

import unittest

from solar.catalog import CATALOG, get_wallpaper, list_wallpapers
from solar.encode import rasterize_svg
from solar.theme import list_themes, load_theme
from solar.verify import check_unique_svg_ids, verify_wallpaper


class CatalogAndScenesTests(unittest.TestCase):
  def test_catalog_contains_all_nine_wallpapers(self) -> None:
    stems = [wp.stem for wp in list_wallpapers()]
    self.assertEqual(
        stems,
        [
            "1-mercury",
            "2-venus",
            "3-earth",
            "4-mars",
            "5-jupiter",
            "6-saturn",
            "7-uranus",
            "8-neptune",
            "9-solar-system",
        ],
    )
    self.assertEqual(get_wallpaper("5-jupiter").status, "production")
    self.assertEqual(get_wallpaper("solar-system").index, 9)
    for wp in list_wallpapers():
      self.assertEqual(wp.status, "production", f"{wp.stem} should be production")

  def test_all_wallpapers_pass_verification_fast(self) -> None:
    pal = load_theme("catppuccin")
    for wp in CATALOG:
      with self.subTest(wallpaper=wp.stem):
        rw = None if wp.stem == "9-solar-system" else 320
        res = verify_wallpaper(wp, pal, raster_width=rw)
        self.assertTrue(res["unique_ids"])
        self.assertTrue(res["unwrapped_loop"])
        self.assertTrue(res["dual_clock"])
        self.assertTrue(res["intro_handoff"])

  def test_solar_system_embeds_all_eight_planets_with_unique_ids(self) -> None:
    pal = load_theme("catppuccin")
    orrery = get_wallpaper("9-solar-system")
    svg = orrery.scene(0, pal)
    check_unique_svg_ids(svg, "9-solar-system scene(0)")
    text = svg.decode("utf-8")
    for idx in range(1, 9):
      self.assertIn(f'id="p{idx}_cut"', text, f"Missing embedded planet p{idx}_ in 9-solar-system")

  def test_light_theme_renders_all_wallpapers(self) -> None:
    light_slug = "catppuccin-latte" if "catppuccin-latte" in list_themes() else "catppuccin"
    pal = load_theme(light_slug)
    for wp in CATALOG:
      with self.subTest(wallpaper=wp.stem, theme=light_slug):
        png = rasterize_svg(wp.scene(0, pal), width=320)
        self.assertTrue(png.startswith(b"\x89PNG"))


if __name__ == "__main__":
  unittest.main()
