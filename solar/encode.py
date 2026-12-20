"""SVG rasterization, 4K H.264 loop/intro encoding, lossless WebP, and preview sheets."""

from __future__ import annotations

import concurrent.futures as cf
import os
import shutil
import subprocess as sp
from pathlib import Path
from typing import TYPE_CHECKING

from .base import FPS, INTRO_FPS, INTRO_FRAMES, LOOP_FRAMES

if TYPE_CHECKING:
  from .base import PlanetWallpaper
  from .theme import ThemePalette

ENCODERS: tuple[str, ...] = ("x264", "vaapi", "auto")
_VAAPI_VF = (
    "scale=out_color_matrix=smpte170m:out_range=tv,"
    "format=nv12,"
    "setparams=color_primaries=smpte170m:color_trc=smpte170m:colorspace=smpte170m:range=tv,"
    "hwupload"
)
_VAAPI_CACHE: dict[str | None, str | None] = {}


def clear_encoder_cache() -> None:
  """Clear cached VA-API device probe results."""
  _VAAPI_CACHE.clear()


def detect_vaapi_device(device: str | None = None) -> str | None:
  """Probe ``/dev/dri/renderD*`` for a working 4K H.264 VA-API encoder device."""
  requested = device or os.environ.get("OMARCHY_SOLAR_VAAPI_DEVICE") or None
  if requested in _VAAPI_CACHE:
    return _VAAPI_CACHE[requested]

  if shutil.which("ffmpeg") is None:
    _VAAPI_CACHE[requested] = None
    return None

  candidates = [Path(requested)] if requested else sorted(Path("/dev/dri").glob("renderD*"))
  for cand in candidates:
    if not cand.exists():
      continue
    probe_cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-vaapi_device", str(cand),
        "-f", "lavfi", "-i", "color=c=black:s=3840x2160:r=24:d=0.1",
        "-frames:v", "1",
        "-vf", _VAAPI_VF,
        "-c:v", "h264_vaapi", "-qp", "12", "-profile:v", "high",
        "-g", "2", "-bf", "0",
        "-colorspace", "smpte170m", "-color_primaries", "smpte170m",
        "-color_trc", "smpte170m", "-color_range", "tv",
        "-f", "null", "-",
    ]
    try:
      proc = sp.run(probe_cmd, capture_output=True, timeout=15, check=False)
    except (OSError, sp.TimeoutExpired):
      continue
    if proc.returncode == 0:
      found = str(cand)
      _VAAPI_CACHE[requested] = found
      return found

  _VAAPI_CACHE[requested] = None
  return None


def resolve_encoder(
    encoder: str = "x264",
    vaapi_device: str | None = None,
) -> tuple[str, str | None]:
  """Resolve encoder mode ('x264', 'vaapi', 'auto') to ``(backend, vaapi_dev)``."""
  if encoder not in ENCODERS:
    raise ValueError(f"Unsupported encoder {encoder!r}. Expected one of: {', '.join(ENCODERS)}")
  if encoder == "x264":
    return "x264", None
  dev = detect_vaapi_device(vaapi_device)
  if encoder == "vaapi":
    if dev is None:
      raise RuntimeError(
          "VA-API H.264 encoding requested (--encoder vaapi), "
          "but no working /dev/dri/renderD* H.264 VA-API device was found"
      )
    return "vaapi", dev
  # auto
  if dev is not None:
    return "vaapi", dev
  return "x264", None


def _build_encode_cmd(
    *,
    fps: int,
    gop: int,
    out_path: Path,
    encoder: str,
    vaapi_device: str | None,
) -> list[str]:
  if encoder == "vaapi":
    assert vaapi_device is not None
    return [
        "ffmpeg", "-loglevel", "error", "-y",
        "-vaapi_device", vaapi_device,
        "-framerate", str(fps), "-f", "image2pipe", "-c:v", "png", "-i", "-",
        "-vf", _VAAPI_VF,
        "-c:v", "h264_vaapi", "-qp", "12", "-profile:v", "high",
        "-g", str(gop), "-bf", "0",
        "-colorspace", "smpte170m", "-color_primaries", "smpte170m",
        "-color_trc", "smpte170m", "-color_range", "tv",
        "-movflags", "+faststart+write_colr",
        str(out_path),
    ]
  return [
      "ffmpeg", "-loglevel", "error", "-y",
      "-framerate", str(fps), "-f", "image2pipe", "-c:v", "png", "-i", "-",
      "-vf", "scale=out_color_matrix=smpte170m:out_range=tv,format=yuv420p",
      "-c:v", "libx264", "-threads", "10", "-preset", "fast", "-qp", "5",
      "-profile:v", "high", "-level:v", "6.0",
      "-g", str(gop), "-bf", "0", "-sc_threshold", "0",
      "-colorspace", "smpte170m", "-color_primaries", "smpte170m",
      "-color_trc", "smpte170m", "-color_range", "tv",
      "-x264-params", "colorprim=smpte170m:transfer=smpte170m:colormatrix=smpte170m",
      "-movflags", "+faststart+write_colr",
      str(out_path),
  ]


def _encode_png_stream(
    *,
    cmd: list[str],
    render_fn,
    frames: int,
    workers: int,
    tmp: Path,
    out_mp4: Path,
) -> Path:
  broken_pipe = False
  try:
    with cf.ThreadPoolExecutor(workers) as pool, sp.Popen(cmd, stdin=sp.PIPE) as enc:
      assert enc.stdin is not None
      try:
        for png in pool.map(render_fn, range(frames)):
          enc.stdin.write(png)
      except BrokenPipeError:
        broken_pipe = True
      finally:
        try:
          enc.stdin.close()
        except BrokenPipeError:
          broken_pipe = True
    if broken_pipe or enc.returncode != 0:
      raise RuntimeError(f"ffmpeg failed encoding {out_mp4} (rc={enc.returncode})")
    tmp.replace(out_mp4)
    return out_mp4
  except BaseException:
    tmp.unlink(missing_ok=True)
    raise


def rasterize_svg(svg_bytes: bytes, width: int | None = None) -> bytes:
  cmd = ["rsvg-convert"]
  if width is not None:
    cmd.extend(["-w", str(width)])
  return sp.check_output(cmd, input=svg_bytes)


def build_still_only_webp(
    wallpaper: PlanetWallpaper,
    palette: ThemePalette,
    out_webp: Path,
    frame: float = 0,
    width: int | None = None,
) -> Path:
  """Render a single lossless WebP directly from SVG (fast path for theme switching)."""
  out_webp.parent.mkdir(parents=True, exist_ok=True)
  png = rasterize_svg(wallpaper.scene(frame, palette), width=width)
  tmp = out_webp.with_suffix(".tmp.webp")
  sp.run(
      [
          "ffmpeg", "-loglevel", "error", "-y",
          "-f", "image2pipe", "-c:v", "png", "-i", "-",
          "-c:v", "libwebp", "-lossless", "1", "-pix_fmt", "bgra",
          str(tmp),
      ],
      input=png,
      check=True,
  )
  tmp.replace(out_webp)
  return out_webp


def extract_still_webp(mp4_path: Path, out_webp: Path) -> Path:
  """Extract pixel-identical lossless frame 0 from an encoded MP4 loop."""
  out_webp.parent.mkdir(parents=True, exist_ok=True)
  tmp = out_webp.with_suffix(".tmp.webp")
  sp.check_call([
      "ffmpeg", "-loglevel", "error", "-y",
      "-i", str(mp4_path),
      "-frames:v", "1", "-pix_fmt", "bgra", "-lossless", "1",
      str(tmp),
  ])
  tmp.replace(out_webp)
  return out_webp


def build_loop_mp4(
    wallpaper: PlanetWallpaper,
    palette: ThemePalette,
    out_mp4: Path,
    *,
    workers: int = 6,
    frames: int | None = None,
    encoder: str = "x264",
    vaapi_device: str | None = None,
) -> Path:
  resolved_enc, resolved_dev = resolve_encoder(encoder, vaapi_device=vaapi_device)
  total_frames = wallpaper.loop_frames if frames is None else frames
  out_mp4.parent.mkdir(parents=True, exist_ok=True)
  tmp = out_mp4.with_suffix(".tmp.mp4")

  def render(i: int) -> bytes:
    return rasterize_svg(wallpaper.scene(i, palette))

  cmd = _build_encode_cmd(
      fps=FPS,
      gop=total_frames,
      out_path=tmp,
      encoder=resolved_enc,
      vaapi_device=resolved_dev,
  )
  return _encode_png_stream(
      cmd=cmd,
      render_fn=render,
      frames=total_frames,
      workers=workers,
      tmp=tmp,
      out_mp4=out_mp4,
  )


def build_intro_mp4(
    wallpaper: PlanetWallpaper,
    palette: ThemePalette,
    out_mp4: Path,
    *,
    workers: int = 6,
    frames: int = INTRO_FRAMES,
    encoder: str = "x264",
    vaapi_device: str | None = None,
) -> Path:
  resolved_enc, resolved_dev = resolve_encoder(encoder, vaapi_device=vaapi_device)
  out_mp4.parent.mkdir(parents=True, exist_ok=True)
  tmp = out_mp4.with_suffix(".tmp.mp4")

  def render(k: int) -> bytes:
    return rasterize_svg(wallpaper.intro_frame(k, palette))

  cmd = _build_encode_cmd(
      fps=INTRO_FPS,
      gop=240,
      out_path=tmp,
      encoder=resolved_enc,
      vaapi_device=resolved_dev,
  )
  return _encode_png_stream(
      cmd=cmd,
      render_fn=render,
      frames=frames,
      workers=workers,
      tmp=tmp,
      out_mp4=out_mp4,
  )


def build_preview_png(
    wallpaper: PlanetWallpaper,
    palette: ThemePalette,
    out_png: Path,
    *,
    frame: float = 0,
    width: int = 1920,
) -> Path:
  out_png.parent.mkdir(parents=True, exist_ok=True)
  png = rasterize_svg(wallpaper.scene(frame, palette), width=width)
  out_png.write_bytes(png)
  return out_png


def build_contact_sheet(
    png_items: list[bytes],
    out_png: Path,
    *,
    cols: int,
    tile_width: int = 640,
) -> Path:
  """Tile a list of PNG images into a single contact sheet via FFmpeg."""
  if not png_items:
    raise ValueError("Cannot build contact sheet with zero images")
  rows = (len(png_items) + cols - 1) // cols
  out_png.parent.mkdir(parents=True, exist_ok=True)
  proc = sp.Popen(
      [
          "ffmpeg", "-loglevel", "error", "-y",
          "-f", "image2pipe", "-c:v", "png", "-i", "-",
          "-vf", f"scale={tile_width}:-1,tile={cols}x{rows}",
          "-frames:v", "1",
          str(out_png),
      ],
      stdin=sp.PIPE,
  )
  assert proc.stdin is not None
  for data in png_items:
    proc.stdin.write(data)
  proc.stdin.close()
  if proc.wait() != 0:
    raise RuntimeError(f"ffmpeg failed building contact sheet {out_png}")
  return out_png
