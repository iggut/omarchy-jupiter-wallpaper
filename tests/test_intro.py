"""Motion and artwork continuity from the first exposure into the live loop."""

import re
import unittest

from solar.base import FPS, INTRO_FPS, INTRO_FRAMES
from solar.catalog import list_wallpapers
from solar.theme import load_theme
from solar.verify import check_unique_svg_ids


class PortraitIntroTests(unittest.TestCase):
  def test_pullback_only_recedes_and_every_layer_finishes_before_landing(self):
    for wp in list_wallpapers()[:8]:
      with self.subTest(wallpaper=wp.stem):
        frames = [wp.intro_params(k) for k in range(INTRO_FRAMES)]
        self.assertGreater(frames[0]["disc"], 1.5)
        self.assertEqual(frames[0]["exposure"], 0)
        self.assertGreater(frames[15]["exposure"], frames[15]["sky"])
        self.assertEqual(frames[-2]["disc"], 1)
        for a, b in zip(frames, frames[1:]):
          self.assertTrue(1 <= b["disc"] <= a["disc"])
          self.assertLess(a["disc"] - b["disc"], .025)
          for key in ("sky", "dust", "exposure", "astro", "compass", "stroke"):
            self.assertTrue(0 <= a[key] <= b[key] <= 1)
          for key in ("sprites", "stars"):
            for prev, cur in zip(a[key], b[key], strict=True):
              self.assertTrue(0 <= prev <= cur <= 1)
        settled = next(f for f in frames if f["camera"] == 0)
        for key in ("sky", "dust", "exposure", "astro", "compass", "stroke"):
          self.assertEqual(settled[key], 1)
        self.assertEqual(settled["sprites"], [1] * wp.companion_count)
        self.assertEqual(settled["stars"], [1] * len(wp.stars))

  def test_planet_is_present_at_first_light_and_motion_continues_through_handoff(self):
    pal = load_theme("catppuccin")
    for wp in list_wallpapers()[:8]:
      with self.subTest(wallpaper=wp.stem):
        early = wp.intro_frame(15, pal)
        check_unique_svg_ids(early, wp.stem)
        self.assertIn(b'id="cut"', early)
        self.assertIn(b'id="intro_wash"', early)
        self.assertFalse(set(re.findall(rb'url\(#([^)]+)\)', early)) - set(re.findall(rb'id="([^"]+)"', early)))
        for before_end in (12, 1, 0):
          k = INTRO_FRAMES - 1 - before_end
          self.assertEqual(wp.intro_frame(k, pal), wp.scene(-before_end * FPS / INTRO_FPS, pal))
