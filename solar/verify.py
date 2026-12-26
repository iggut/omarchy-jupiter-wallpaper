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


def video_keyframe_indices(video_path: Path) -> set[int]:
  """Return 0-based frame indices encoded as I-frames (keyframes)."""
  raw = sp.check_output(
      [
          "ffprobe", "-v", "error",
          "-select_streams", "v:0",
          "-show_entries", "frame=pict_type",
          "-of", "csv=p=0",
          str(video_path),
      ],
      text=True,
  )
  return {i for i, line in enumerate(raw.splitlines()) if line.startswith("I")}


def iframe_baseline_offset(
    change_fn,
    keyframes: set[int],
    fast_frames: int,
    loop_frames: int,
    *,
    median_fn=median,
    max_allowed: float = 0.45,
) -> float:
  """Measure typical I-frame re-quantization bump on non-seam interior keyframes."""
  interior = sorted(k for k in keyframes if 0 < k < loop_frames and k % fast_frames != 0)
  if not interior:
    return 0.0
  if len(interior) > 16:
    step_i = len(interior) / 16.0
    interior = [interior[int(i * step_i)] for i in range(16)]
  bumps = []
  for k in interior:
    nb = median_fn(change_fn(k + j) for j in range(-5, 6) if j)
    bumps.append(max(0.0, change_fn(k) - nb))
  offset = float(median_fn(bumps))
  if offset > max_allowed:
    raise ValueError(f"I-frame quantization offset too large: {offset:.3f} > {max_allowed:.3f}")
  return offset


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

  keyframes = video_keyframe_indices(video_path)
  offset = iframe_baseline_offset(change, keyframes, FAST_FRAMES, frames)
  nearby = median(change(j) for j in range(-5, 6) if j)
  step = change(0)
  expected = nearby + (offset if 0 in keyframes else 0.0)
  if expected > 0 and not 0.65 <= step / expected <= 1.35 and abs(step - expected) > 0.10:
    raise ValueError(
        f"Seam discontinuity in {video_path.name}: frame 0 change={step:.3f}, expected={expected:.3f}"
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


def check_orbit_video(planet: PlanetWallpaper, video_path: Path) -> None:
  """Check both the globe and the surrounding moon tracks at each fast wrap."""
  from .base import RADIUS
  from .orbits import SCALES

  side = 310
  size = side * side
  frames = planet.loop_frames
  pixels = sp.check_output([
      "ffmpeg", "-v", "error", "-i", str(video_path), "-vf",
      f"crop=1240:1240:1300:460,scale={side}:{side}", "-pix_fmt", "gray", "-f", "rawvideo", "-",
  ])
  if len(pixels) != frames * size:
    raise ValueError(f"Expected {frames} decoded frames")
  radius = RADIUS * SCALES[planet.slug] / 2
  globe, tracks = [], []
  for i in range(size):
    x, y = i % side - side/2, i // side - side/2
    if x*x + y*y < radius**2:
      globe.append(i)
    elif x*x + y*y < 154**2:
      tracks.append(i)

  keyframes = video_keyframe_indices(video_path)
  for label, region in (("globe", globe), ("moon tracks", tracks)):
    def change(k):
      a, b = ((k - 1) % frames) * size, (k % frames) * size
      return sum(abs(pixels[a+i] - pixels[b+i]) for i in region) / len(region)

    offset = iframe_baseline_offset(change, keyframes, planet.fast_frames, frames)
    for k in range(0, frames, planet.fast_frames):
      nearby = median(change(k+j) for j in range(-5, 6) if j)
      step = change(k)
      expected = nearby + (offset if k in keyframes else 0.0)
      if (label == "globe" and not step) or abs(step-expected) > max(.12, .25*expected):
        raise ValueError(f"{label} hesitates or jumps at frame {k} ({step:.3f} vs {expected:.3f})")
