"""Automated loop recurrence, SVG ID uniqueness, intro handoff, and seam checks."""

from __future__ import annotations

import re
import subprocess as sp
from collections import Counter
from pathlib import Path
from statistics import median
from typing import TYPE_CHECKING

from .base import FAST_FRAMES, INTRO_FRAMES, LOOP_FRAMES
from .encode import rasterize_svg

if TYPE_CHECKING:
  from .base import PlanetWallpaper
  from .theme import ThemePalette

_ID_RE = re.compile(r'\bid="([^"]+)"')


def check_unique_svg_ids(svg_bytes: bytes, label: str = "scene") -> None:
  text = svg_bytes.decode("utf-8")
  counts = Counter(_ID_RE.findall(text))
  dups = {k: v for k, v in counts.items() if v > 1}
  if dups:
    raise ValueError(f"{label} contains duplicate SVG IDs: {dups}")


def check_generic_video_seam(video_path: Path, frames: int = LOOP_FRAMES) -> None:
  """Measure decoded RGB change across the loop seam versus adjacent frames."""
  width, height = 320, 180
  size = width * height * 3
  pixels = sp.check_output([
      "ffmpeg", "-v", "error", "-i", str(video_path),
      "-vf", f"scale={width}:{height}", "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
  ])
  actual_frames = len(pixels) // size
  if actual_frames != frames or len(pixels) % size != 0:
    raise ValueError(f"Expected {frames} decoded frames in {video_path}, got {actual_frames}")

  def change(k: int) -> float:
    a = ((k - 1) % frames) * size
    b = (k % frames) * size
    return sum(abs(pixels[a + i] - pixels[b + i]) for i in range(0, size, 9)) / (size // 9)

  nearby = median(change(j) for j in range(-5, 6) if j)
  step = change(0)
  if nearby > 0 and not 0.65 <= step / nearby <= 1.35 and abs(step - nearby) > 0.10:
    raise ValueError(
        f"Seam discontinuity in {video_path.name}: frame 0 change={step:.3f}, nearby median={nearby:.3f}"
    )


def verify_wallpaper(
    wallpaper: PlanetWallpaper,
    palette: ThemePalette,
    *,
    raster_width: int | None = None,
    video_path: Path | None = None,
) -> dict[str, object]:
  """Run the full verification suite for a wallpaper under a given theme."""
  s0 = wallpaper.scene(0, palette)
  s_mid = wallpaper.scene(wallpaper.fast_frames, palette)
  s_intro_mid = wallpaper.intro_frame(80, palette)
  s_intro_end = wallpaper.intro_frame(INTRO_FRAMES - 1, palette)

  check_unique_svg_ids(s0, f"{wallpaper.stem} scene(0)")
  check_unique_svg_ids(s_intro_mid, f"{wallpaper.stem} intro(80)")

  for f in (0, 0.5):
    for boundary in (wallpaper.fast_frames, wallpaper.loop_frames):
      incoming = wallpaper.scene(boundary + f, palette)
      outgoing = wallpaper.draw_frame(f + wallpaper.fast_frames, boundary + f, palette)
      if rasterize_svg(incoming, width=raster_width) != rasterize_svg(outgoing, width=raster_width):
        raise ValueError(
            f"{wallpaper.stem} ({palette.slug}): unwrapped scene fails to repeat at frame {boundary + f}"
        )

  if s0 == s_mid:
    raise ValueError(f"{wallpaper.stem}: slow loop cycle repeats prematurely at frame {wallpaper.fast_frames}")

  if s_intro_end != s0:
    raise ValueError(f"{wallpaper.stem}: intro frame {INTRO_FRAMES - 1} does not land on scene(0)")

  result: dict[str, object] = {
      "stem": wallpaper.stem,
      "theme": palette.slug,
      "unique_ids": True,
      "unwrapped_loop": True,
      "dual_clock": True,
      "intro_handoff": True,
  }

  if video_path is not None:
    if not video_path.is_file():
      raise FileNotFoundError(f"Video not found: {video_path}")
    wallpaper.verify_extra(video_path)
    check_generic_video_seam(video_path, frames=wallpaper.loop_frames)
    result["video_verified"] = str(video_path)

  return result
