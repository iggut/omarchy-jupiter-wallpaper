from __future__ import annotations

import sys
import unittest
from pathlib import Path

from solar.encode import rasterize_svg
from solar.planets.jupiter import JupiterWallpaper
from solar.theme import list_themes, load_theme

OUTPUTS_DIR = Path(__file__).resolve().parent.parent / "outputs"


class JupiterParityTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls) -> None:
    sys.path.insert(0, str(OUTPUTS_DIR))
    import intro as orig_intro
    import planet as orig_planet

    cls.orig_planet = orig_planet
    cls.orig_intro = orig_intro
    cls.jupiter = JupiterWallpaper()
    cls.catppuccin = load_theme("catppuccin")

  def test_scene_byte_identical_to_outputs_planet_py(self) -> None:
    for frame in (0, 96, 192):
      with self.subTest(frame=frame):
        self.assertEqual(
            self.jupiter.scene(frame, self.catppuccin),
            self.orig_planet.scene(frame),
        )

  def test_intro_byte_identical_to_outputs_intro_py(self) -> None:
    for k in (0, 80, 164):
      with self.subTest(frame=k):
        self.assertEqual(
            self.jupiter.intro_frame(k, self.catppuccin),
            self.orig_intro.frame(k),
        )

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
