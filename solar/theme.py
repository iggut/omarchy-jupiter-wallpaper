"""Omarchy theme loader and perceptual palette derivation engine.

Loads any Omarchy ``colors.toml`` (current active theme, stock/user slug with
overlay support, or direct file path) and derives a complete ``ThemePalette``
matching the flat-cutout + dry-brush visual language of the Jupiter reference.

For Catppuccin Mocha (the original reference palette), exact original hex
literals are returned so Jupiter renders byte-for-byte identically to
``outputs/planet.py``.
"""

from __future__ import annotations

import colorsys
import hashlib
import os
import re
import shutil
import subprocess as sp
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .paths import omarchy_current_dir, omarchy_path, omarchy_theme_roots

BUILTIN_CATPPUCCIN_MOCHA: dict[str, str] = {
    "mode": "dark",
    "accent": "#89b4fa",
    "selection": "#45475a",
    "muted": "#585b70",
    "background": "#1e1e2e",
    "dark_background": "#161622",
    "darker_background": "#101019",
    "lighter_background": "#313244",
    "foreground": "#cdd6f4",
    "dark_foreground": "#6c7086",
    "light_foreground": "#bac2de",
    "bright_foreground": "#cdd6f4",
    "red": "#f38ba8",
    "yellow": "#f9e2af",
    "orange": "#f6b6ab",
    "green": "#a6e3a1",
    "cyan": "#94e2d5",
    "blue": "#89b4fa",
    "magenta": "#f5c2e7",
    "brown": "#7b5b55",
    "bright_red": "#f38ba8",
    "bright_yellow": "#f9e2af",
    "bright_green": "#a6e3a1",
    "bright_cyan": "#94e2d5",
    "bright_blue": "#89b4fa",
    "bright_magenta": "#f5c2e7",
    "icon_mark": "#cba6f7",
}

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def normalize_slug(name: str) -> str:
  """Normalize display names like 'Tokyo Night' to theme slugs like 'tokyo-night'."""
  return re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")


def hex_to_rgb(color: str) -> tuple[int, int, int]:
  c = color.strip().lstrip("#")
  if len(c) == 3:
    c = "".join(ch * 2 for ch in c)
  if len(c) != 6:
    raise ValueError(f"Expected #rrggbb hex color, got {color!r}")
  return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def rgb_to_hex(rgb: tuple[float | int, float | int, float | int]) -> str:
  r, g, b = (max(0, min(255, round(v))) for v in rgb)
  return f"#{r:02x}{g:02x}{b:02x}"


def mix(c1: str, c2: str, t: float) -> str:
  """Linearly interpolate between two hex colors (t=0 -> c1, t=1 -> c2)."""
  t = max(0.0, min(1.0, t))
  r1, g1, b1 = hex_to_rgb(c1)
  r2, g2, b2 = hex_to_rgb(c2)
  return rgb_to_hex((r1 + (r2 - r1) * t, g1 + (g2 - g1) * t, b1 + (b2 - b1) * t))


def _srgb_channel_to_linear(v: float) -> float:
  c = v / 255.0
  return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(color: str) -> float:
  r, g, b = hex_to_rgb(color)
  return (
      0.2126 * _srgb_channel_to_linear(r)
      + 0.7152 * _srgb_channel_to_linear(g)
      + 0.0722 * _srgb_channel_to_linear(b)
  )


def contrast_ratio(c1: str, c2: str) -> float:
  l1, l2 = relative_luminance(c1), relative_luminance(c2)
  hi, lo = max(l1, l2), min(l1, l2)
  return (hi + 0.05) / (lo + 0.05)


def color_distance(c1: str, c2: str) -> float:
  r1, g1, b1 = hex_to_rgb(c1)
  r2, g2, b2 = hex_to_rgb(c2)
  return ((r1 - r2) ** 2 + (g1 - g2) ** 2 + (b1 - b2) ** 2) ** 0.5


def adjust_hsl(color: str, dh: float = 0.0, ds: float = 0.0, dl: float = 0.0) -> str:
  r, g, b = (v / 255.0 for v in hex_to_rgb(color))
  h, l, s = colorsys.rgb_to_hls(r, g, b)
  h = (h + dh) % 1.0
  s = max(0.0, min(1.0, s + ds))
  l = max(0.0, min(1.0, l + dl))
  nr, ng, nb = colorsys.hls_to_rgb(h, l, s)
  return rgb_to_hex((nr * 255.0, ng * 255.0, nb * 255.0))


def ensure_contrast(fg: str, bg: str, min_ratio: float) -> str:
  """Shift ``fg`` lightness away from ``bg`` until WCAG contrast >= ``min_ratio``."""
  if contrast_ratio(fg, bg) >= min_ratio:
    return fg
  bg_lum = relative_luminance(bg)
  target = "#ffffff" if bg_lum < 0.5 else "#000000"
  candidate = fg
  for step in range(1, 21):
    candidate = mix(fg, target, step / 20.0)
    if contrast_ratio(candidate, bg) >= min_ratio:
      return candidate
  return target


def saturation(color: str) -> float:
  r, g, b = (v / 255.0 for v in hex_to_rgb(color))
  _, _, s = colorsys.rgb_to_hls(r, g, b)
  return s


def is_valid_hex(color: str) -> bool:
  return bool(_HEX_RE.match(color))


@dataclass(frozen=True)
class ThemePalette:
  """Resolved semantic palette consumed by all Solar System wallpapers."""

  slug: str
  mode: str  # "dark" or "light"
  raw_hash: str

  # Core medallion / figure-ground roles
  void: str
  ink: str
  sky_start: str
  sky_end: str
  cut_highlight: str
  cut_shadow: str
  rim_light: str

  # Companion eyes
  eye_grad_0: str
  eye_grad_1: str
  eye_sclera: tuple[str, str, str, str]
  eye_blink: str
  catchlight: str
  catchlight_soft: str

  # Storm / vortex roles (Great Red Spot, Great Dark Spot, flares)
  storm_grad: tuple[str, str, str]
  storm_shade: str
  storm_rim: str
  storm_vein_ochre: str
  storm_darks: tuple[str, str, str, str, str, str]
  storm_lights: tuple[str, str, str, str, str]
  storm_fringe_warm: str
  storm_fringe_cool: str

  # Mineral / terrain / atmospheric palette
  gold: str
  peach: str
  lava: str
  lava_apron: str
  rust: str
  ridge_dark: str
  rose: str
  blush: str
  blush_bright: str
  ejecta_core: str
  mint: str
  ice: str
  blue: str
  periwinkle: str
  mauve: str
  frost: str
  chalk: str
  chalk_mauve: str
  chalk_mid: str
  chalk_dark: str
  slate_1: str
  slate_2: str
  slate_3: str
  slate_4: str
  plume_core: str
  plume_shadow: str

  # Extended solar-system tokens
  sun_core: str
  sun_mid: str
  sun_outer: str
  sun_flare: str
  green: str
  orbit_line: str

  def all_hex_colors(self) -> list[str]:
    colors: list[str] = []
    for value in self.__dict__.values():
      if isinstance(value, str) and value.startswith("#"):
        colors.append(value)
      elif isinstance(value, tuple):
        for item in value:
          if isinstance(item, str) and item.startswith("#"):
            colors.append(item)
    return colors


def _hash_raw(raw: dict[str, str], slug: str) -> str:
  payload = f"slug={slug}\n" + "\n".join(f"{k}={raw[k]}" for k in sorted(raw))
  return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _catppuccin_reference_palette(raw_hash: str) -> ThemePalette:
  """Exact Catppuccin Mocha reference palette matching outputs/planet.py verbatim."""
  return ThemePalette(
      slug="catppuccin",
      mode="dark",
      raw_hash=raw_hash,
      void="#181826",
      ink="#181826",
      sky_start="#B795FC",
      sky_end="#F7C1E6",
      cut_highlight="#ffe6f7",
      cut_shadow="#62497f",
      rim_light="#f5c2e7",
      eye_grad_0="#cba6f7",
      eye_grad_1="#f5c2e7",
      eye_sclera=("#f8e5f1", "#e6c1f2", "#c29cf0", "#a17ee0"),
      eye_blink="#cba6f7",
      catchlight="#ffffff",
      catchlight_soft="#f5e0dc",
      storm_grad=("#fab387", "#f2a6a0", "#e78a9b"),
      storm_shade="#983e61",
      storm_rim="#ffdbc0",
      storm_vein_ochre="#ffd4aa",
      storm_darks=("#a04465", "#b44869", "#983e61", "#8f385b", "#8a3756", "#9a3859"),
      storm_lights=("#ffdfbc", "#ffdbbc", "#fff0cf", "#ffdda9", "#ffe1ad"),
      storm_fringe_warm="#eba0ac",
      storm_fringe_cool="#d0a6f3",
      gold="#f9e2af",
      peach="#fab387",
      lava="#f38ba8",
      lava_apron="#ea724f",
      rust="#eba0ac",
      ridge_dark="#ad685d",
      rose="#f5c2e7",
      blush="#f2cdcd",
      blush_bright="#f5e0dc",
      ejecta_core="#fff5e9",
      mint="#94e2d5",
      ice="#89dceb",
      blue="#89b4fa",
      periwinkle="#b4befe",
      mauve="#cba6f7",
      frost="#cdd6f4",
      chalk="#f2d5cf",
      chalk_mauve="#c9a6b6",
      chalk_mid="#947281",
      chalk_dark="#705565",
      slate_1="#777fae",
      slate_2="#575e82",
      slate_3="#717ba6",
      slate_4="#616888",
      plume_core="#ffdbc0",
      plume_shadow="#983e61",
      sun_core="#fff5e9",
      sun_mid="#f9e2af",
      sun_outer="#fab387",
      sun_flare="#f38ba8",
      green="#a6e3a1",
      orbit_line="#62497f",
  )


def _is_catppuccin_mocha_reference(slug: str, raw: dict[str, str]) -> bool:
  return (
      slug == "catppuccin"
      and raw.get("background", "").lower() == "#1e1e2e"
      and raw.get("magenta", "").lower() == "#f5c2e7"
      and raw.get("accent", "").lower() == "#89b4fa"
  )


def _derive_palette(slug: str, raw: dict[str, str]) -> ThemePalette:
  raw_hash = _hash_raw(raw, slug)
  if _is_catppuccin_mocha_reference(slug, raw):
    return _catppuccin_reference_palette(raw_hash)

  bg = raw.get("background", "#1e1e2e")
  dark_bg = raw.get("dark_background", mix(bg, "#000000", 0.25))
  lighter_bg = raw.get("lighter_background", mix(bg, "#ffffff", 0.12))
  fg = raw.get("foreground", "#cdd6f4")
  dark_fg = raw.get("dark_foreground", mix(fg, bg, 0.5))
  light_fg = raw.get("light_foreground", fg)
  bright_fg = raw.get("bright_foreground", fg)

  selection = raw.get("selection", lighter_bg)
  muted = raw.get("muted", dark_fg)
  accent = raw.get("accent", fg)
  icon_mark_raw = raw.get("icon_mark", "")
  icon_mark = icon_mark_raw if is_valid_hex(icon_mark_raw) else ""

  red = raw.get("red", accent)
  yellow = raw.get("yellow", bright_fg)
  orange = raw.get("orange", mix(red, yellow, 0.5))
  green = raw.get("green", accent)
  cyan = raw.get("cyan", accent)
  blue = raw.get("blue", accent)
  magenta = raw.get("magenta", accent)
  brown = raw.get("brown", mix(orange, dark_bg, 0.45))

  bright_red = raw.get("bright_red", red)
  bright_yellow = raw.get("bright_yellow", yellow)
  bright_cyan = raw.get("bright_cyan", cyan)
  bright_blue = raw.get("bright_blue", blue)
  bright_magenta = raw.get("bright_magenta", magenta)

  mode = raw.get("mode", "").lower()
  if mode not in ("dark", "light"):
    mode = "light" if relative_luminance(bg) > 0.45 else "dark"

  # Detect near-monochrome themes so the medallion gradient remains visible.
  monochrome = max(
      saturation(accent),
      saturation(magenta),
      saturation(red),
      saturation(blue),
      saturation(cyan),
      saturation(yellow),
  ) < 0.08

  if mode == "light":
    void = bg
    ink = mix(fg, "#000000", 0.35)
    if relative_luminance(ink) > 0.08:
      ink = mix(ink, "#000000", 0.65)

    if monochrome:
      sky_start = mix(muted, void, 0.28)
      sky_end = mix(selection, void, 0.15)
    else:
      sky_base_a = icon_mark or mix(magenta, accent, 0.45)
      sky_base_b = mix(bright_magenta, mix(orange, bright_fg, 0.25), 0.22)
      sky_start = mix(sky_base_a, void, 0.38)
      sky_end = mix(sky_base_b, void, 0.48)
      if color_distance(sky_start, sky_end) < 28:
        sky_end = adjust_hsl(sky_start, dh=0.08, ds=0.04, dl=0.10)

    sky_start = ensure_contrast(sky_start, ink, 5.0)
    sky_end = ensure_contrast(sky_end, ink, 5.0)
    # Keep light-mode medallion distinctly separated from paper void.
    if color_distance(sky_start, void) < 22:
      sky_start = mix(sky_start, ink, 0.16)
    if color_distance(sky_end, void) < 16:
      sky_end = mix(sky_end, sky_start, 0.32)
    sky_start = ensure_contrast(sky_start, ink, 4.5)
    sky_end = ensure_contrast(sky_end, ink, 4.5)
  else:
    void = mix(dark_bg, bg, 0.25)
    ink = void

    if monochrome:
      sky_start = ensure_contrast(mix(muted, fg, 0.45), ink, 4.8)
      sky_end = ensure_contrast(mix(light_fg, bright_fg, 0.55), ink, 7.5)
    else:
      sky_base_a = icon_mark or mix(magenta, accent, 0.40)
      sky_base_b = mix(bright_magenta, bright_foreground_or(bright_fg, light_fg), 0.22)
      sky_start = ensure_contrast(adjust_hsl(sky_base_a, ds=0.04, dl=0.04), ink, 4.5)
      sky_end = ensure_contrast(adjust_hsl(sky_base_b, dl=0.08), ink, 5.5)
      if color_distance(sky_start, sky_end) < 35:
        sky_end = ensure_contrast(adjust_hsl(sky_start, dh=0.07, dl=0.16), ink, 6.2)

  # Cutout lighting and rim
  cut_highlight = ensure_contrast(mix(sky_end, "#ffffff", 0.52), ink, 6.5)
  cut_shadow = mix(sky_start, ink, 0.48)
  rim_light = ensure_contrast(mix(sky_end, bright_magenta if not monochrome else bright_fg, 0.45), ink, 5.0)

  # Eye colors harmonized to sky
  eye_grad_0 = ensure_contrast(mix(sky_start, magenta if not monochrome else fg, 0.35), ink, 4.5)
  eye_grad_1 = ensure_contrast(sky_end, ink, 5.0)
  eye_sclera = (
      mix(sky_end, "#ffffff", 0.68),
      mix(sky_end, sky_start, 0.28),
      mix(sky_start, sky_end, 0.18),
      mix(sky_start, ink, 0.22),
  )
  eye_blink = eye_grad_0
  catchlight = "#ffffff"
  catchlight_soft = mix(sky_end, "#fff5ee", 0.55)

  # Storm / vortex colors anchored to warm theme accents (orange / red / yellow)
  storm_core_warm = ensure_contrast(mix(orange, bright_yellow, 0.28), ink, 4.2)
  storm_mid_warm = mix(storm_core_warm, bright_red, 0.42)
  storm_edge_warm = mix(bright_red, magenta, 0.26)
  storm_shade = mix(red, ink, 0.42) if mode == "dark" else mix(red, "#000000", 0.38)
  storm_rim = ensure_contrast(mix(orange, "#fff3e0", 0.58), storm_shade, 4.0)
  storm_vein_ochre = ensure_contrast(mix(yellow, "#ffe8c8", 0.42), storm_shade, 3.8)
  storm_darks = (
      mix(red, storm_shade, 0.38),
      mix(bright_red, storm_shade, 0.28),
      storm_shade,
      mix(storm_shade, ink, 0.14),
      mix(storm_shade, ink, 0.20),
      mix(red, storm_shade, 0.46),
  )
  storm_lights = (
      mix(storm_rim, "#fff8e8", 0.28),
      storm_rim,
      mix(storm_rim, "#ffffff", 0.45),
      mix(storm_vein_ochre, "#fff2d0", 0.25),
      mix(storm_vein_ochre, "#fff5dc", 0.35),
  )
  storm_fringe_warm = mix(bright_red, storm_core_warm, 0.35)
  storm_fringe_cool = mix(sky_start, sky_end, 0.35)

  # Mineral / terrain tokens
  gold = ensure_contrast(bright_yellow if not monochrome else mix(fg, "#f0d8a8", 0.18), ink, 4.0)
  peach = ensure_contrast(mix(orange, bright_yellow, 0.22), ink, 3.8)
  lava = ensure_contrast(bright_red, ink, 3.6)
  lava_apron = mix(orange, red, 0.42)
  rust = mix(red, orange, 0.30)
  ridge_dark = mix(brown, red, 0.28)
  rose = ensure_contrast(mix(magenta, sky_end, 0.32), ink, 4.0)
  blush = mix(red, "#fff0ee", 0.45)
  blush_bright = mix(blush, "#ffffff", 0.38)
  ejecta_core = "#fff5e9"
  mint = ensure_contrast(mix(green, bright_cyan, 0.48), ink, 4.0)
  ice = ensure_contrast(bright_cyan, ink, 4.0)
  blue_t = ensure_contrast(bright_blue, ink, 3.8)
  periwinkle = ensure_contrast(mix(blue_t, sky_start, 0.40), ink, 4.2)
  mauve = ensure_contrast(mix(magenta, sky_start, 0.45), ink, 4.0)
  frost = ensure_contrast(mix(bright_fg, ice, 0.18) if mode == "dark" else mix(void, ice, 0.22), ink, 4.5)
  chalk = mix(light_fg, orange, 0.28) if mode == "dark" else mix(blush, void, 0.28)
  chalk_mauve = mix(chalk, magenta, 0.28)
  chalk_mid = mix(chalk_mauve, ink, 0.35)
  chalk_dark = mix(chalk_mauve, ink, 0.56)
  slate_1 = mix(periwinkle, ink, 0.28)
  slate_2 = mix(periwinkle, ink, 0.48)
  slate_3 = mix(blue_t, ink, 0.32)
  slate_4 = mix(blue_t, ink, 0.46)
  plume_core = storm_rim
  plume_shadow = storm_shade

  sun_core = "#fff8ec"
  sun_mid = ensure_contrast(bright_yellow if not monochrome else "#f2e2be", ink, 4.5)
  sun_outer = ensure_contrast(mix(orange, bright_yellow, 0.18), ink, 3.8)
  sun_flare = lava
  orbit_line = mix(sky_start, ink, 0.42) if mode == "dark" else mix(ink, void, 0.52)

  return ThemePalette(
      slug=slug,
      mode=mode,
      raw_hash=raw_hash,
      void=void,
      ink=ink,
      sky_start=sky_start,
      sky_end=sky_end,
      cut_highlight=cut_highlight,
      cut_shadow=cut_shadow,
      rim_light=rim_light,
      eye_grad_0=eye_grad_0,
      eye_grad_1=eye_grad_1,
      eye_sclera=eye_sclera,
      eye_blink=eye_blink,
      catchlight=catchlight,
      catchlight_soft=catchlight_soft,
      storm_grad=(storm_core_warm, storm_mid_warm, storm_edge_warm),
      storm_shade=storm_shade,
      storm_rim=storm_rim,
      storm_vein_ochre=storm_vein_ochre,
      storm_darks=storm_darks,
      storm_lights=storm_lights,
      storm_fringe_warm=storm_fringe_warm,
      storm_fringe_cool=storm_fringe_cool,
      gold=gold,
      peach=peach,
      lava=lava,
      lava_apron=lava_apron,
      rust=rust,
      ridge_dark=ridge_dark,
      rose=rose,
      blush=blush,
      blush_bright=blush_bright,
      ejecta_core=ejecta_core,
      mint=mint,
      ice=ice,
      blue=blue_t,
      periwinkle=periwinkle,
      mauve=mauve,
      frost=frost,
      chalk=chalk,
      chalk_mauve=chalk_mauve,
      chalk_mid=chalk_mid,
      chalk_dark=chalk_dark,
      slate_1=slate_1,
      slate_2=slate_2,
      slate_3=slate_3,
      slate_4=slate_4,
      plume_core=plume_core,
      plume_shadow=plume_shadow,
      sun_core=sun_core,
      sun_mid=sun_mid,
      sun_outer=sun_outer,
      sun_flare=sun_flare,
      green=ensure_contrast(green, ink, 3.8),
      orbit_line=orbit_line,
  )


def bright_foreground_or(primary: str, fallback: str) -> str:
  return primary if primary else fallback


def _find_omarchy_theme_color() -> str | None:
  if os.environ.get("OMARCHY_SOLAR_NO_OMARCHY_THEME_COLOR") == "1":
    return None
  found = shutil.which("omarchy-theme-color")
  if found:
    return found
  fallback = omarchy_path() / "bin" / "omarchy-theme-color"
  if fallback.is_file() and os.access(fallback, os.X_OK):
    return str(fallback)
  return None


def _read_via_omarchy_theme_color(path: Path) -> dict[str, str] | None:
  cli = _find_omarchy_theme_color()
  if not cli:
    return None
  try:
    proc = sp.run(
        [cli, "--file", str(path), "--all"],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
  except (OSError, sp.TimeoutExpired):
    return None
  if proc.returncode != 0:
    return None
  resolved: dict[str, str] = {}
  for line in proc.stdout.splitlines():
    if "\t" not in line:
      continue
    k, v = line.split("\t", 1)
    k = k.strip()
    v = v.strip()
    if not k or not v:
      continue
    resolved[k] = v
  return resolved or None


def _resolve_legacy_aliases_fallback(
    raw: dict[str, str],
    *,
    colors_dir: Path | None = None,
    light_mode: bool = False,
) -> dict[str, str]:
  """Pure-Python offline fallback mirroring Omarchy's legacy alias cascade."""
  out = {k: v for k, v in raw.items() if isinstance(v, str) and v.strip()}

  def _alias(key: str, fallback: str) -> None:
    if not out.get(key) and out.get(fallback):
      out[key] = out[fallback]

  for key, fb in (
      ("background", "bg"),
      ("dark_background", "dark_bg"),
      ("darker_background", "darker_bg"),
      ("lighter_background", "lighter_bg"),
      ("foreground", "fg"),
      ("dark_foreground", "dark_fg"),
      ("light_foreground", "light_fg"),
      ("bright_foreground", "bright_fg"),
  ):
    _alias(key, fb)

  _alias("background", "color0")
  _alias("foreground", "color7")

  for key, fb in (
      ("red", "color1"),
      ("green", "color2"),
      ("yellow", "color3"),
      ("blue", "color4"),
      ("magenta", "color5"),
      ("cyan", "color6"),
      ("bright_red", "color9"),
      ("bright_green", "color10"),
      ("bright_yellow", "color11"),
      ("bright_blue", "color12"),
      ("bright_magenta", "color13"),
      ("bright_cyan", "color14"),
  ):
    _alias(key, fb)

  _alias("magenta", "purple")
  _alias("bright_magenta", "bright_purple")
  _alias("light_foreground", "color7")
  _alias("light_foreground", "foreground")
  _alias("bright_foreground", "color15")
  _alias("bright_foreground", "foreground")
  _alias("dark_foreground", "color8")
  _alias("dark_foreground", "foreground")
  _alias("muted", "color8")
  _alias("muted", "dark_foreground")
  _alias("selection", "selection_background")
  _alias("selection", "color8")
  _alias("accent", "color4")
  _alias("orange", "yellow")

  if not out.get("mode"):
    if out.get("theme_type"):
      out["mode"] = out["theme_type"]
    elif light_mode or (colors_dir is not None and (colors_dir / "light.mode").is_file()):
      out["mode"] = "light"

  return out


def _escape_toml_string(value: str) -> str:
  return value.replace("\\", "\\\\").replace('"', '\\"')


def _read_toml(path: Path) -> dict[str, str]:
  data = tomllib.loads(path.read_text(encoding="utf-8"))
  return {k: str(v) for k, v in data.items() if isinstance(v, str)}


def _read_colors_file(path: Path) -> dict[str, str]:
  resolved = _read_via_omarchy_theme_color(path)
  if resolved is not None:
    return resolved
  return _resolve_legacy_aliases_fallback(_read_toml(path), colors_dir=path.parent)


def _read_merged_colors_files(paths: list[Path]) -> dict[str, str]:
  if len(paths) == 1:
    return _read_colors_file(paths[0])

  merged: dict[str, str] = {}
  for path in paths:
    merged.update(_read_toml(path))

  has_light_mode = any((p.parent / "light.mode").is_file() for p in paths)
  if _find_omarchy_theme_color() is not None:
    with tempfile.TemporaryDirectory(prefix="omarchy-solar-colors-") as tmp_dir:
      tmp_root = Path(tmp_dir)
      tmp_file = tmp_root / "colors.toml"
      lines = [f'{k} = "{_escape_toml_string(v)}"' for k, v in merged.items()]
      tmp_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
      if has_light_mode and not merged.get("mode") and not merged.get("theme_type"):
        (tmp_root / "light.mode").touch()
      resolved = _read_via_omarchy_theme_color(tmp_file)
      if resolved is not None:
        return resolved

  return _resolve_legacy_aliases_fallback(
      merged,
      colors_dir=paths[-1].parent,
      light_mode=has_light_mode,
  )


def list_themes() -> list[str]:
  """Return sorted unique theme slugs available on the system (plus built-in fallback)."""
  found: set[str] = set()
  for root in omarchy_theme_roots():
    if not root.is_dir():
      continue
    for entry in root.iterdir():
      if entry.is_dir() and (entry / "colors.toml").is_file():
        found.add(entry.name)
  if not found:
    found.add("catppuccin")
  return sorted(found)


def _load_raw_theme(spec: str) -> tuple[str, dict[str, str]]:
  spec_path = Path(spec).expanduser()
  if spec_path.is_file():
    slug = normalize_slug(spec_path.parent.name if spec_path.name == "colors.toml" else spec_path.stem) or "custom"
    return slug, _read_colors_file(spec_path)

  if spec == "current":
    state_dir = omarchy_current_dir()
    name_file = state_dir / "theme.name"
    colors_file = state_dir / "theme" / "colors.toml"
    slug = normalize_slug(name_file.read_text(encoding="utf-8")) if name_file.is_file() else "catppuccin"
    if colors_file.is_file():
      return slug or "catppuccin", _read_colors_file(colors_file)
    return "catppuccin", dict(BUILTIN_CATPPUCCIN_MOCHA)

  slug = normalize_slug(spec)
  candidates = [
      root / slug / "colors.toml"
      for root in omarchy_theme_roots()
      if (root / slug / "colors.toml").is_file()
  ]
  if candidates:
    return slug, _read_merged_colors_files(candidates)

  if slug == "catppuccin":
    return "catppuccin", dict(BUILTIN_CATPPUCCIN_MOCHA)

  raise FileNotFoundError(
      f"Omarchy theme {spec!r} not found. Available: {', '.join(list_themes())}"
  )


def load_theme(spec: str = "current") -> ThemePalette:
  """Load and derive a ``ThemePalette`` from 'current', a theme slug, or a TOML path."""
  slug, raw = _load_raw_theme(spec)
  return _derive_palette(slug, raw)
