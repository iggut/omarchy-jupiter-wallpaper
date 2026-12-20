from __future__ import annotations

import re
import unittest
from pathlib import Path

from solar.base import FAST_FRAMES, INTRO_FRAMES
from solar.encode import rasterize_svg
from solar.planets.jupiter import JupiterWallpaper
from solar.theme import list_themes, load_theme
from solar.verify import verify_wallpaper

JUPITER_PY = Path(__file__).resolve().parent.parent / "solar" / "planets" / "jupiter.py"


class JupiterTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls) -> None:
    cls.jupiter = JupiterWallpaper()
    cls.catppuccin = load_theme("catppuccin")

  def test_verification_gates_and_dual_clock(self) -> None:
    res = verify_wallpaper(self.jupiter, self.catppuccin, raster_width=320)
    self.assertTrue(res["unique_ids"])
    self.assertTrue(res["unwrapped_loop"])
    self.assertTrue(res["dual_clock"])
    self.assertTrue(res["intro_handoff"])
    self.assertEqual(
        self.jupiter.intro_frame(INTRO_FRAMES - 1, self.catppuccin),
        self.jupiter.scene(0, self.catppuccin),
    )
    self.assertNotEqual(
        self.jupiter.scene(0, self.catppuccin),
        self.jupiter.scene(FAST_FRAMES, self.catppuccin),
    )

  def test_sculptural_layers_and_no_hardcoded_hex(self) -> None:
    svg_text = self.jupiter.scene(0, self.catppuccin).decode("utf-8")
    self.assertIn('id="jbase"', svg_text)
    self.assertIn('id="jglow"', svg_text)
    src = JUPITER_PY.read_text(encoding="utf-8")
    self.assertIsNone(re.search(r"#[0-9a-fA-F]{6}", src))

  def test_themed_renders_succeed_and_differ(self) -> None:
    available = set(list_themes())
    targets = [t for t in ("catppuccin", "tokyo-night", "gruvbox", "catppuccin-latte") if t in available]
    self.assertGreaterEqual(len(targets), 1)
    rendered = {}
    for slug in targets:
      pal = load_theme(slug)
      png = rasterize_svg(self.jupiter.scene(0, pal), width=320)
      self.assertTrue(png.startswith(b"\x89PNG"))
      rendered[slug] = png
    if len(rendered) > 1:
      self.assertEqual(len(set(rendered.values())), len(rendered))


if __name__ == "__main__":
  unittest.main()
