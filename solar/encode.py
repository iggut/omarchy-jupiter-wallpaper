"""SVG rasterization, 4K H.264/HEVC loop & intro encoding, lossless WebP, and preview sheets."""

from __future__ import annotations

import collections
import concurrent.futures as cf
import os
import shutil
import subprocess as sp
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from .backdrop import render_outer_backdrop_svg
from .base import FPS, INTRO_FPS, INTRO_FRAMES, LOOP_FRAMES
from .raster import crop_svg_viewport, rasterize_svg_png, render_svg_raw_bgr0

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
_VAAPI_HEVC_CACHE: dict[str | None, str | None] = {}

# Solo loop exact 1:1 4K center: 800x800 SVG units -> 1600x1600 in 4K at (1120, 280)
_SOLO_LOOP_CROP = (560, 140, 800, 800)
_SOLO_LOOP_RENDER = 1600
_SOLO_LOOP_PAD = (1120, 280)

# ProcessPoolExecutor per-worker state
_WORKER_WP: PlanetWallpaper | None = None
_WORKER_PAL: ThemePalette | None = None
_WORKER_MODE: str = "loop"
_WORKER_CROP: tuple[int, int, int, int] | None = None
_WORKER_SIZE: tuple[int, int] = (3840, 2160)


def clear_encoder_cache() -> None:
  """Clear cached VA-API device probe results."""
  _VAAPI_CACHE.clear()
  _VAAPI_HEVC_CACHE.clear()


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


def detect_vaapi_hevc_device(device: str | None = None) -> str | None:
  """Probe ``/dev/dri/renderD*`` for a working 1600x1600 HEVC VA-API encoder device."""
  requested = device or os.environ.get("OMARCHY_SOLAR_VAAPI_DEVICE") or None
  if requested in _VAAPI_HEVC_CACHE:
    return _VAAPI_HEVC_CACHE[requested]

  if shutil.which("ffmpeg") is None:
    _VAAPI_HEVC_CACHE[requested] = None
    return None

  candidates = [Path(requested)] if requested else sorted(Path("/dev/dri").glob("renderD*"))
  for cand in candidates:
    if not cand.exists():
      continue
    probe_cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-vaapi_device", str(cand),
        "-f", "lavfi", "-i", "color=c=black:s=1600x1600:r=24:d=0.1",
        "-frames:v", "1",
        "-vf", _VAAPI_VF,
        "-c:v", "hevc_vaapi", "-qp", "12",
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
      _VAAPI_HEVC_CACHE[requested] = found
      return found

  _VAAPI_HEVC_CACHE[requested] = None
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
      "-c:v", "libx264", "-threads", "10", "-preset", "fast", "-crf", "12",
      "-profile:v", "high", "-level:v", "6.0",
      "-g", str(gop), "-bf", "0", "-sc_threshold", "0",
      "-colorspace", "smpte170m", "-color_primaries", "smpte170m",
      "-color_trc", "smpte170m", "-color_range", "tv",
      "-x264-params", "colorprim=smpte170m:transfer=smpte170m:colormatrix=smpte170m",
      "-movflags", "+faststart+write_colr",
      str(out_path),
  ]


def _color_args(encoder: str) -> list[str]:
  args = [
      "-colorspace", "smpte170m", "-color_primaries", "smpte170m",
      "-color_trc", "smpte170m", "-color_range", "tv",
  ]
  if encoder != "vaapi":
    args.extend(["-x264-params", "colorprim=smpte170m:transfer=smpte170m:colormatrix=smpte170m"])
  return args


def _void_hex_color(palette: ThemePalette) -> str:
  raw = palette.void.lstrip("#")
  if len(raw) == 6:
    return f"0x{raw}"
  return "0x000000"


def _build_raw_loop_cmd(
    *,
    in_w: int,
    in_h: int,
    fps: int,
    gop: int,
    out_path: Path,
    encoder: str,
    vaapi_device: str | None,
    portrait_path: Path | None = None,
    portrait_hevc_dev: str | None = None,
    solo_pad: tuple[int, int] | None = None,
    solo_scale: int | None = None,
    void_color: str = "0x000000",
    backdrop_png: Path | None = None,
) -> list[str]:
  cmd = ["ffmpeg", "-loglevel", "error", "-y"]
  if encoder == "vaapi":
    assert vaapi_device is not None
    cmd.extend(["-vaapi_device", vaapi_device])
  elif portrait_path is not None and portrait_hevc_dev is not None:
    cmd.extend(["-vaapi_device", portrait_hevc_dev])

  if backdrop_png is not None:
    cmd.extend(["-loop", "1", "-framerate", str(fps), "-i", str(backdrop_png)])

  cmd.extend([
      "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{in_w}x{in_h}", "-r", str(fps), "-i", "-",
  ])

  main_fmt = _VAAPI_VF if encoder == "vaapi" else "scale=out_color_matrix=smpte170m:out_range=tv,format=yuv420p"

  if backdrop_png is not None:
    px, py = solo_pad if solo_pad is not None else (0, 0)
    fg_prep = f"scale={solo_scale}:{solo_scale}:flags=lanczos,format=rgb24" if solo_scale is not None else "format=rgb24"
    if portrait_path is not None:
      use_hevc = portrait_hevc_dev is not None and (encoder == "vaapi" or vaapi_device is None)
      p_fmt = _VAAPI_VF if use_hevc else "scale=out_color_matrix=smpte170m:out_range=tv,format=yuv420p"
      fc = (
          f"[1:v]split=2[p_in][fg];"
          f"[0:v]format=rgb24[bg];"
          f"[fg]{fg_prep}[fg_rgb];"
          f"[bg][fg_rgb]overlay={px}:{py}:shortest=1:format=rgb[m_rgb];"
          f"[m_rgb]{main_fmt}[m_out];"
          f"[p_in]{p_fmt}[p_out]"
      )
      cmd.extend(["-filter_complex", fc])
      cmd.extend(["-map", "[m_out]"])
      if encoder == "vaapi":
        cmd.extend(["-c:v", "h264_vaapi", "-qp", "12", "-profile:v", "high", "-g", str(gop), "-bf", "0"])
      else:
        cmd.extend([
            "-c:v", "libx264", "-threads", "10", "-preset", "fast", "-crf", "12",
            "-profile:v", "high", "-level:v", "6.0", "-g", str(gop), "-bf", "0", "-sc_threshold", "0",
        ])
      cmd.extend(_color_args(encoder))
      cmd.extend(["-movflags", "+faststart+write_colr", str(out_path)])

      cmd.extend(["-map", "[p_out]"])
      if use_hevc:
        cmd.extend(["-c:v", "hevc_vaapi", "-qp", "12", "-g", str(gop), "-bf", "0"])
        cmd.extend(_color_args("vaapi"))
      else:
        cmd.extend([
            "-c:v", "libx264", "-threads", "6", "-preset", "fast", "-crf", "12",
            "-profile:v", "high", "-g", str(gop), "-bf", "0", "-sc_threshold", "0",
        ])
        cmd.extend(_color_args("x264"))
      cmd.extend(["-movflags", "+faststart+write_colr", str(portrait_path)])
      return cmd

    fc = (
        f"[0:v]format=rgb24[bg];"
        f"[1:v]{fg_prep}[fg_rgb];"
        f"[bg][fg_rgb]overlay={px}:{py}:shortest=1:format=rgb[m_rgb];"
        f"[m_rgb]{main_fmt}[m_out]"
    )
    cmd.extend(["-filter_complex", fc, "-map", "[m_out]"])
    if encoder == "vaapi":
      cmd.extend(["-c:v", "h264_vaapi", "-qp", "12", "-profile:v", "high", "-g", str(gop), "-bf", "0"])
    else:
      cmd.extend([
          "-c:v", "libx264", "-threads", "10", "-preset", "fast", "-crf", "12",
          "-profile:v", "high", "-level:v", "6.0", "-g", str(gop), "-bf", "0", "-sc_threshold", "0",
      ])
    cmd.extend(_color_args(encoder))
    cmd.extend(["-movflags", "+faststart+write_colr", str(out_path)])
    return cmd

  # Build main RGB->4K transform (pad strictly in RGB space BEFORE YUV matrix conversion).
  main_rgb_steps: list[str] = []
  if solo_scale is not None:
    main_rgb_steps.append(f"scale={solo_scale}:{solo_scale}:flags=lanczos")
  if solo_pad is not None:
    px, py = solo_pad
    main_rgb_steps.append(f"pad=3840:2160:{px}:{py}:color={void_color}")
  main_rgb = ",".join(main_rgb_steps)

  main_vf = f"{main_rgb},{main_fmt}" if main_rgb else main_fmt

  if portrait_path is not None:
    use_hevc = portrait_hevc_dev is not None and (encoder == "vaapi" or vaapi_device is None)
    p_fmt = _VAAPI_VF if use_hevc else "scale=out_color_matrix=smpte170m:out_range=tv,format=yuv420p"
    fc = f"[0:v]split=2[p_in][m_in];[p_in]{p_fmt}[p_out];[m_in]{main_vf}[m_out]"
    cmd.extend(["-filter_complex", fc])

    # Main 4K H.264 output
    cmd.extend(["-map", "[m_out]"])
    if encoder == "vaapi":
      cmd.extend(["-c:v", "h264_vaapi", "-qp", "12", "-profile:v", "high", "-g", str(gop), "-bf", "0"])
    else:
      cmd.extend([
          "-c:v", "libx264", "-threads", "10", "-preset", "fast", "-crf", "12",
          "-profile:v", "high", "-level:v", "6.0", "-g", str(gop), "-bf", "0", "-sc_threshold", "0",
      ])
    cmd.extend(_color_args(encoder))
    cmd.extend(["-movflags", "+faststart+write_colr", str(out_path)])

    # Compact 1600x1600 portrait output (HEVC VA-API when available, else x264)
    cmd.extend(["-map", "[p_out]"])
    if use_hevc:
      cmd.extend(["-c:v", "hevc_vaapi", "-qp", "12", "-g", str(gop), "-bf", "0"])
      cmd.extend(_color_args("vaapi"))
    else:
      cmd.extend([
          "-c:v", "libx264", "-threads", "6", "-preset", "fast", "-crf", "12",
          "-profile:v", "high", "-g", str(gop), "-bf", "0", "-sc_threshold", "0",
      ])
      cmd.extend(_color_args("x264"))
    cmd.extend(["-movflags", "+faststart+write_colr", str(portrait_path)])
    return cmd

  cmd.extend(["-vf", main_vf])
  if encoder == "vaapi":
    cmd.extend(["-c:v", "h264_vaapi", "-qp", "12", "-profile:v", "high", "-g", str(gop), "-bf", "0"])
  else:
    cmd.extend([
        "-c:v", "libx264", "-threads", "10", "-preset", "fast", "-crf", "12",
        "-profile:v", "high", "-level:v", "6.0", "-g", str(gop), "-bf", "0", "-sc_threshold", "0",
    ])
  cmd.extend(_color_args(encoder))
  cmd.extend(["-movflags", "+faststart+write_colr", str(out_path)])
  return cmd


def _worker_init(
    slug: str,
    palette: ThemePalette,
    mode: str,
    crop: tuple[int, int, int, int] | None,
    out_w: int,
    out_h: int,
) -> None:
  global _WORKER_WP, _WORKER_PAL, _WORKER_MODE, _WORKER_CROP, _WORKER_SIZE
  from .catalog import get_wallpaper

  _WORKER_WP = get_wallpaper(slug)
  _WORKER_PAL = palette
  _WORKER_MODE = mode
  _WORKER_CROP = crop
  _WORKER_SIZE = (out_w, out_h)


def _render_frame_bytes(
    wp: PlanetWallpaper,
    pal: ThemePalette,
    idx: int,
    mode: str,
    crop: tuple[int, int, int, int] | None,
    out_w: int,
    out_h: int,
) -> bytes:
  svg = wp.intro_frame(idx, pal) if mode == "intro" else wp.scene(idx, pal)
  if crop is not None:
    x, y, vw, vh = crop
    svg = crop_svg_viewport(svg, x, y, vw, vh, out_w, out_h)
  return render_svg_raw_bgr0(svg, out_w, out_h)


def _render_frame_worker(idx: int) -> bytes:
  assert _WORKER_WP is not None and _WORKER_PAL is not None
  return _render_frame_bytes(
      _WORKER_WP,
      _WORKER_PAL,
      idx,
      _WORKER_MODE,
      _WORKER_CROP,
      _WORKER_SIZE[0],
      _WORKER_SIZE[1],
  )


def _encode_raw_stream(
    *,
    cmd: list[str],
    wallpaper: PlanetWallpaper,
    palette: ThemePalette,
    mode: str,
    crop: tuple[int, int, int, int] | None,
    out_w: int,
    out_h: int,
    frames: int,
    workers: int,
    outputs: list[tuple[Path, Path]],
) -> None:
  """Render frames in parallel with a bounded sliding window and pipe raw bgr0 to FFmpeg."""
  broken_pipe = False
  max_workers = max(1, workers)
  try:
    with sp.Popen(cmd, stdin=sp.PIPE) as enc:
      assert enc.stdin is not None
      try:
        if frames <= 4 or max_workers == 1:
          for i in range(frames):
            enc.stdin.write(_render_frame_bytes(wallpaper, palette, i, mode, crop, out_w, out_h))
        else:
          in_flight = max(2, max_workers * 2)
          with cf.ProcessPoolExecutor(
              max_workers=max_workers,
              initializer=_worker_init,
              initargs=(wallpaper.slug, palette, mode, crop, out_w, out_h),
          ) as pool:
            pending: collections.deque[cf.Future[bytes]] = collections.deque()
            next_idx = 0
            while next_idx < frames and len(pending) < in_flight:
              pending.append(pool.submit(_render_frame_worker, next_idx))
              next_idx += 1
            while pending:
              data = pending.popleft().result()
              if next_idx < frames:
                pending.append(pool.submit(_render_frame_worker, next_idx))
                next_idx += 1
              enc.stdin.write(data)
      except BrokenPipeError:
        broken_pipe = True
      finally:
        try:
          enc.stdin.close()
        except BrokenPipeError:
          broken_pipe = True
    if broken_pipe or enc.returncode != 0:
      names = ", ".join(str(final) for _, final in outputs)
      raise RuntimeError(f"ffmpeg failed encoding {names} (rc={enc.returncode})")
    for tmp, final in outputs:
      tmp.replace(final)
  except BaseException:
    for tmp, _ in outputs:
      tmp.unlink(missing_ok=True)
    raise


def rasterize_svg(svg_bytes: bytes, width: int | None = None) -> bytes:
  return rasterize_svg_png(svg_bytes, width=width)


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
    portrait_out: Path | None = None,
    gop: int = 48,
) -> Path:
  resolved_enc, resolved_dev = resolve_encoder(encoder, vaapi_device=vaapi_device)
  total_frames = wallpaper.loop_frames if frames is None else frames
  out_mp4.parent.mkdir(parents=True, exist_ok=True)
  tmp_main = out_mp4.with_suffix(".tmp.mp4")
  outputs: list[tuple[Path, Path]] = [(tmp_main, out_mp4)]

  is_solo = wallpaper.slug != "solar-system"
  crop = _SOLO_LOOP_CROP if is_solo else None
  in_w, in_h = (_SOLO_LOOP_RENDER, _SOLO_LOOP_RENDER) if is_solo else (3840, 2160)
  solo_pad = _SOLO_LOOP_PAD if is_solo else None

  tmp_portrait: Path | None = None
  portrait_hevc_dev: str | None = None
  if is_solo and portrait_out is not None:
    portrait_out.parent.mkdir(parents=True, exist_ok=True)
    tmp_portrait = portrait_out.with_suffix(".tmp.mp4")
    outputs.append((tmp_portrait, portrait_out))
    portrait_hevc_dev = detect_vaapi_hevc_device(resolved_dev or vaapi_device) if resolved_enc == "vaapi" else None

  def _run_with_backdrop(backdrop_png: Path | None) -> None:
    cmd = _build_raw_loop_cmd(
        in_w=in_w,
        in_h=in_h,
        fps=FPS,
        gop=gop,
        out_path=tmp_main,
        encoder=resolved_enc,
        vaapi_device=resolved_dev,
        portrait_path=tmp_portrait,
        portrait_hevc_dev=portrait_hevc_dev,
        solo_pad=solo_pad,
        solo_scale=None,
        void_color=_void_hex_color(palette),
        backdrop_png=backdrop_png,
    )
    _encode_raw_stream(
        cmd=cmd,
        wallpaper=wallpaper,
        palette=palette,
        mode="loop",
        crop=crop,
        out_w=in_w,
        out_h=in_h,
        frames=total_frames,
        workers=workers,
        outputs=outputs,
    )

  if is_solo:
    bg_png_bytes = rasterize_svg(render_outer_backdrop_svg(wallpaper, palette), width=3840)
    if portrait_out is not None:
      bg_path = portrait_out.with_name(f"{wallpaper.stem}-bg.png")
      tmp_bg = bg_path.with_suffix(".tmp.png")
      tmp_bg.write_bytes(bg_png_bytes)
      tmp_bg.replace(bg_path)
      _run_with_backdrop(bg_path)
      # Ensure backdrop mtime >= finished loop mtime so live/solar.h accepts the crop+backdrop pair.
      os.utime(bg_path, None)
    else:
      with tempfile.TemporaryDirectory(prefix="omarchy-solar-bg-") as tmp_dir:
        bg_path = Path(tmp_dir) / f"{wallpaper.stem}-bg.png"
        bg_path.write_bytes(bg_png_bytes)
        _run_with_backdrop(bg_path)
  else:
    _run_with_backdrop(None)
  return out_mp4


def build_intro_mp4(
    wallpaper: PlanetWallpaper,
    palette: ThemePalette,
    out_mp4: Path,
    *,
    workers: int = 6,
    frames: int = INTRO_FRAMES,
    encoder: str = "x264",
    vaapi_device: str | None = None,
    gop: int = 30,
) -> Path:
  resolved_enc, resolved_dev = resolve_encoder(encoder, vaapi_device=vaapi_device)
  out_mp4.parent.mkdir(parents=True, exist_ok=True)
  tmp = out_mp4.with_suffix(".tmp.mp4")

  crop = None
  in_w, in_h = 3840, 2160
  solo_pad = None

  cmd = _build_raw_loop_cmd(
      in_w=in_w,
      in_h=in_h,
      fps=INTRO_FPS,
      gop=gop,
      out_path=tmp,
      encoder=resolved_enc,
      vaapi_device=resolved_dev,
      solo_pad=solo_pad,
      solo_scale=None,
      void_color=_void_hex_color(palette),
  )
  _encode_raw_stream(
      cmd=cmd,
      wallpaper=wallpaper,
      palette=palette,
      mode="intro",
      crop=crop,
      out_w=in_w,
      out_h=in_h,
      frames=frames,
      workers=workers,
      outputs=[(tmp, out_mp4)],
  )
  return out_mp4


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
