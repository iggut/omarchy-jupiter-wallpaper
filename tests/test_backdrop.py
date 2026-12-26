from __future__ import annotations

import re
import subprocess as sp
import unittest
from math import cos, hypot, radians, sin
from pathlib import Path

from solar.backdrop import render_outer_backdrop_svg
from solar.catalog import get_wallpaper, list_wallpapers
from solar.geometry import View
from solar.raster import rasterize_svg_png
from solar.svg import MEDALLION_CX, MEDALLION_CY
from solar.theme import hex_to_rgb, list_themes, load_theme

BACKDROP_PY = Path(__file__).resolve().parent.parent / "solar" / "backdrop.py"


class BackdropTests(unittest.TestCase):
  def test_no_hardcoded_hex_or_globe_outline_stroke(self) -> None:
    src = BACKDROP_PY.read_text(encoding="utf-8")
    self.assertIsNone(re.search(r"#[0-9a-fA-F]{6}", src))
    self.assertNotIn('stroke-width="4" stroke-opacity=".78"', src)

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
          svg = render_outer_backdrop_svg(wp, pal)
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
          # Outer corner paper-cut curtain must be visibly distinct from palette.void.
          corner_idx = (20 * w + 40) * 3
          cr, cg, cb = raw[corner_idx], raw[corner_idx + 1], raw[corner_idx + 2]
          self.assertGreater(
              max(abs(cr - vr), abs(cg - vg), abs(cb - vb)),
              4,
              f"{wp.slug} ({pal.slug}) missing outer paper-cut curtain at top-left corner",
          )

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
