"""Build compact 1600x1600 live-camera portrait videos from existing 4K solar loops."""

from __future__ import annotations

import json
import subprocess as sp
import sys
from pathlib import Path

from solar.backdrop import render_outer_backdrop_svg
from solar.base import FPS
from solar.catalog import list_wallpapers
from solar.encode import detect_vaapi_hevc_device
from solar.geometry import SYSTEM_FRAMES
from solar.raster import rasterize_svg_png
from solar.theme import load_theme


def build_portraits(loops_dir: Path, device: str | None = None) -> list[Path]:
  out_dir = loops_dir / ".solar-portraits"
  out_dir.mkdir(parents=True, exist_ok=True)
  hevc_dev = detect_vaapi_hevc_device(device)
  try:
    palette = load_theme(loops_dir.parent.name)
  except FileNotFoundError:
    palette = load_theme("current")
  built: list[Path] = []
  for wp in list_wallpapers()[:8]:
    src = loops_dir / f"{wp.stem}.mp4"
    if not src.is_file():
      raise FileNotFoundError(f"Missing 4K loop: {src}")
    info = json.loads(
        sp.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(src)])
    )["streams"][0]
    if (info["width"], info["height"], int(info["nb_frames"]), info["avg_frame_rate"]) != (
        3840, 2160, SYSTEM_FRAMES, f"{FPS}/1"
    ):
      raise ValueError(f"Need a matching 4K solar loop for {src}")
    dst = out_dir / f"{wp.stem}.mp4"
    tmp = dst.with_suffix(".tmp.mp4")
    cmd = ["ffmpeg", "-y", "-v", "warning"]
    if hevc_dev:
      cmd += [
          "-vaapi_device", hevc_dev,
          "-i", str(src),
          "-vf", (
              "crop=1600:1600:1120:280,"
              "scale=out_color_matrix=smpte170m:out_range=tv,format=nv12,"
              "setparams=color_primaries=smpte170m:color_trc=smpte170m:colorspace=smpte170m:range=tv,"
              "hwupload"
          ),
          "-an", "-c:v", "hevc_vaapi", "-qp", "12", "-g", "48", "-bf", "0",
          "-colorspace", "smpte170m", "-color_primaries", "smpte170m",
          "-color_trc", "smpte170m", "-color_range", "tv",
          "-movflags", "+faststart+write_colr",
          str(tmp),
      ]
    else:
      cmd += [
          "-i", str(src),
          "-vf", (
              "crop=1600:1600:1120:280,"
              "scale=out_color_matrix=smpte170m:out_range=tv,format=yuv420p"
          ),
          "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "12",
          "-profile:v", "high", "-g", "48", "-bf", "0", "-sc_threshold", "0",
          "-colorspace", "smpte170m", "-color_primaries", "smpte170m",
          "-color_trc", "smpte170m", "-color_range", "tv",
          "-x264-params", "colorprim=smpte170m:transfer=smpte170m:colormatrix=smpte170m",
          "-movflags", "+faststart+write_colr",
          str(tmp),
      ]
    sp.run(cmd, check=True)
    tmp.replace(dst)
    bg_dst = out_dir / f"{wp.stem}-bg.png"
    bg_tmp = bg_dst.with_suffix(".tmp.png")
    bg_tmp.write_bytes(rasterize_svg_png(render_outer_backdrop_svg(wp, palette), width=3840))
    bg_tmp.replace(bg_dst)
    built.append(dst)
  return built


if __name__ == "__main__":
  dev = sys.argv[2] if len(sys.argv) > 2 else None
  build_portraits(Path(sys.argv[1]), dev)
