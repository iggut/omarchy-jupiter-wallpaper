from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from solar.theme import (
    BUILTIN_CATPPUCCIN_MOCHA,
    _derive_palette,
    _find_omarchy_theme_color,
    color_distance,
    contrast_ratio,
    is_valid_hex,
    list_themes,
    load_theme,
    relative_luminance,
)

LEGACY_LIGHT_TOML = """\
bg = "#f5f0e6"
fg = "#2b2a27"
color0 = "#f5f0e6"
color1 = "#b85c5c"
color2 = "#5e7f5e"
color3 = "#b08b3e"
color4 = "#4a6fa5"
purple = "#8a5a83"
color6 = "#4a8787"
color7 = "#2b2a27"
color8 = "#7c776f"
color9 = "#d06868"
color10 = "#6f966f"
color11 = "#c79e4a"
color12 = "#5b83bd"
bright_purple = "#a56f9e"
color14 = "#5ba1a1"
color15 = "#1b1a17"
"""


class ThemePaletteTests(unittest.TestCase):
  def test_all_installed_themes_produce_valid_contrasting_palettes(self) -> None:
    slugs = list_themes()
    self.assertGreaterEqual(len(slugs), 1)
    for slug in slugs:
      with self.subTest(theme=slug):
        pal = load_theme(slug)
        for color in pal.all_hex_colors():
          self.assertTrue(is_valid_hex(color), f"Invalid hex {color!r} in theme {slug}")
        # Medallion sky must contrast crisply against dark silhouette ink.
        self.assertGreaterEqual(contrast_ratio(pal.sky_start, pal.ink), 4.0)
        self.assertGreaterEqual(contrast_ratio(pal.sky_end, pal.ink), 4.0)
        # Sky gradient must not collapse to a flat single color.
        self.assertGreater(color_distance(pal.sky_start, pal.sky_end), 8.0)
        if pal.mode == "light":
          self.assertGreater(relative_luminance(pal.void), 0.45)
          self.assertLess(relative_luminance(pal.ink), 0.12)
          self.assertGreater(color_distance(pal.sky_start, pal.void), 15.0)
        else:
          self.assertEqual(pal.void, pal.ink)

  def test_catppuccin_reference_exact_hexes(self) -> None:
    pal = _derive_palette("catppuccin", BUILTIN_CATPPUCCIN_MOCHA)
    self.assertEqual(pal.void, "#181826")
    self.assertEqual(pal.ink, "#181826")
    self.assertEqual(pal.sky_start, "#B795FC")
    self.assertEqual(pal.sky_end, "#F7C1E6")
    self.assertEqual(pal.cut_highlight, "#ffe6f7")
    self.assertEqual(pal.cut_shadow, "#62497f")
    self.assertEqual(pal.eye_sclera, ("#f8e5f1", "#e6c1f2", "#c29cf0", "#a17ee0"))
    self.assertEqual(pal.storm_grad, ("#fab387", "#f2a6a0", "#e78a9b"))

  def test_display_name_normalization(self) -> None:
    if "tokyo-night" in list_themes():
      self.assertEqual(load_theme("Tokyo Night").slug, "tokyo-night")
      self.assertEqual(load_theme("Tokyo Night").raw_hash, load_theme("tokyo-night").raw_hash)

  def test_unknown_theme_raises(self) -> None:
    with self.assertRaises(FileNotFoundError):
      load_theme("nonexistent-theme-xyz-12345")

  def test_omarchy_theme_color_and_fallback_catppuccin_parity(self) -> None:
    pal_default = load_theme("catppuccin")
    with mock.patch.dict(os.environ, {"OMARCHY_SOLAR_NO_OMARCHY_THEME_COLOR": "1"}):
      pal_fallback = load_theme("catppuccin")
    self.assertEqual(pal_default.void, pal_fallback.void)
    self.assertEqual(pal_default.ink, pal_fallback.ink)
    self.assertEqual(pal_default.sky_start, pal_fallback.sky_start)
    self.assertEqual(pal_default.sky_end, pal_fallback.sky_end)
    self.assertEqual(pal_default.storm_grad, pal_fallback.storm_grad)

  def test_legacy_aliases_and_light_mode_file(self) -> None:
    with tempfile.TemporaryDirectory() as tmp:
      theme_dir = Path(tmp) / "legacy-paper"
      theme_dir.mkdir()
      toml_path = theme_dir / "colors.toml"
      toml_path.write_text(LEGACY_LIGHT_TOML, encoding="utf-8")
      (theme_dir / "light.mode").touch()

      # Pure-Python fallback
      with mock.patch.dict(os.environ, {"OMARCHY_SOLAR_NO_OMARCHY_THEME_COLOR": "1"}):
        pal_fb = load_theme(str(toml_path))
      self.assertEqual(pal_fb.slug, "legacy-paper")
      self.assertEqual(pal_fb.mode, "light")
      self.assertEqual(pal_fb.void, "#f5f0e6")
      self.assertGreaterEqual(contrast_ratio(pal_fb.sky_start, pal_fb.ink), 4.0)
      for color in pal_fb.all_hex_colors():
        self.assertTrue(is_valid_hex(color), f"Invalid fallback hex {color!r}")

      # Primary omarchy-theme-color path (when installed on host)
      if _find_omarchy_theme_color() is not None:
        pal_cli = load_theme(str(toml_path))
        self.assertEqual(pal_cli.slug, "legacy-paper")
        self.assertEqual(pal_cli.mode, "light")
        self.assertEqual(pal_cli.void, "#f5f0e6")
        self.assertGreaterEqual(contrast_ratio(pal_cli.sky_start, pal_cli.ink), 4.0)
        for color in pal_cli.all_hex_colors():
          self.assertTrue(is_valid_hex(color), f"Invalid omarchy-theme-color hex {color!r}")

  def test_xdg_overlay_and_current_theme_env_vars(self) -> None:
    with tempfile.TemporaryDirectory() as tmp:
      root = Path(tmp)
      stock_dir = root / "omarchy" / "themes" / "demo-overlay"
      user_dir = root / "config" / "omarchy" / "themes" / "demo-overlay"
      cur_dir = root / "state" / "omarchy" / "current" / "theme"
      stock_dir.mkdir(parents=True)
      user_dir.mkdir(parents=True)
      cur_dir.mkdir(parents=True)

      (stock_dir / "colors.toml").write_text(
          'background = "#101218"\nforeground = "#e0e4f0"\naccent = "#5588ff"\nmagenta = "#bb88ff"\n',
          encoding="utf-8",
      )
      (user_dir / "colors.toml").write_text(
          'accent = "#ffaa44"\norange = "#ff9933"\n',
          encoding="utf-8",
      )
      (stock_dir / "light.mode").touch()

      (cur_dir.parent / "theme.name").write_text("Demo Current\n", encoding="utf-8")
      (cur_dir / "colors.toml").write_text(
          'background = "#12151f"\nforeground = "#dce2f5"\naccent = "#66ccaa"\nmagenta = "#d896ff"\n',
          encoding="utf-8",
      )

      env = {
          "OMARCHY_PATH": str(root / "omarchy"),
          "XDG_CONFIG_HOME": str(root / "config"),
          "XDG_STATE_HOME": str(root / "state"),
      }
      with mock.patch.dict(os.environ, env):
        self.assertEqual(list_themes(), ["demo-overlay"])
        pal_merged = load_theme("demo-overlay")
        # light.mode preserved from stock dir when merging stock + overlay
        self.assertEqual(pal_merged.mode, "light")
        self.assertEqual(pal_merged.void, "#101218")

        pal_cur = load_theme("current")
        self.assertEqual(pal_cur.slug, "demo-current")
        self.assertEqual(pal_cur.mode, "dark")


if __name__ == "__main__":
  unittest.main()
