from __future__ import annotations

import json
import subprocess as sp
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from solar.catalog import get_wallpaper
from solar.encode import (
    _build_encode_cmd,
    build_intro_mp4,
    build_loop_mp4,
    clear_encoder_cache,
    detect_vaapi_device,
    resolve_encoder,
)
from solar.install import install_wallpapers
from solar.nebula import FLOW_FRAMES
from solar.raster import has_native_rsvg, rasterize_svg_png, render_svg_raw_bgr0
from solar.theme import load_theme


class EncodeTests(unittest.TestCase):
  def setUp(self) -> None:
    clear_encoder_cache()

  def test_resolve_encoder_x264_and_invalid(self) -> None:
    self.assertEqual(resolve_encoder("x264"), ("x264", None))
    with self.assertRaises(ValueError):
      resolve_encoder("nvenc-unknown")

  def test_resolve_encoder_vaapi_missing_device(self) -> None:
    bogus = "/dev/dri/renderD999999"
    with self.assertRaises(RuntimeError):
      resolve_encoder("vaapi", vaapi_device=bogus)
    self.assertEqual(resolve_encoder("auto", vaapi_device=bogus), ("x264", None))

  def test_build_encode_cmd_metadata(self) -> None:
    out = Path("/tmp/dummy.mp4")
    x264_cmd = _build_encode_cmd(fps=24, gop=384, out_path=out, encoder="x264", vaapi_device=None)
    self.assertIn("libx264", x264_cmd)
    self.assertIn("smpte170m", x264_cmd)
    self.assertIn("tv", x264_cmd)
    self.assertIn("+faststart+write_colr", x264_cmd)
    self.assertIn("0", x264_cmd)

    vaapi_cmd = _build_encode_cmd(
        fps=24,
        gop=384,
        out_path=out,
        encoder="vaapi",
        vaapi_device="/dev/dri/renderD129",
    )
    self.assertIn("h264_vaapi", vaapi_cmd)
    self.assertIn("-vaapi_device", vaapi_cmd)
    self.assertIn("smpte170m", vaapi_cmd)
    self.assertIn("tv", vaapi_cmd)
    self.assertIn("+faststart+write_colr", vaapi_cmd)
    self.assertNotIn("-level:v", vaapi_cmd)
    vf = vaapi_cmd[vaapi_cmd.index("-vf") + 1]
    self.assertLess(vf.index("setparams="), vf.index("hwupload"))

  def test_only_overview_loop_uses_finer_vaapi_quantization(self) -> None:
    palette = load_theme("catppuccin")
    with (
        tempfile.TemporaryDirectory() as tmp,
        mock.patch("solar.encode.detect_vaapi_device", return_value="/dev/dri/renderD129"),
        mock.patch("solar.encode._encode_raw_stream") as stream,
    ):
      for slug, build, qp in (("solar-system", build_loop_mp4, "8"),
                              ("solar-system", build_intro_mp4, "12"),
                              ("earth", build_loop_mp4, "12")):
        with self.subTest(slug=slug, mode=build.__name__):
          build(get_wallpaper(slug), palette, Path(tmp) / "test.mp4", encoder="vaapi")
          cmd = stream.call_args.kwargs["cmd"]
          self.assertEqual(cmd[cmd.index("-qp") + 1], qp)

  def test_vaapi_smoke_encode_when_available(self) -> None:
    dev = detect_vaapi_device()
    if dev is None:
      self.skipTest("No working 4K H.264 VA-API render node on this host")
    wp = get_wallpaper("1-mercury")
    pal = load_theme("catppuccin")
    with tempfile.TemporaryDirectory() as tmp:
      out_mp4 = Path(tmp) / "mercury-vaapi.mp4"
      build_loop_mp4(wp, pal, out_mp4, workers=2, frames=2, encoder="vaapi", vaapi_device=dev)
      self.assertTrue(out_mp4.is_file())
      self.assertGreater(out_mp4.stat().st_size, 0)
      raw = sp.check_output(
          [
              "ffprobe", "-v", "error",
              "-select_streams", "v:0",
              "-show_entries", (
                  "stream=codec_name,profile,width,height,pix_fmt,"
                  "color_range,color_space,color_transfer,color_primaries"
              ),
              "-of", "json",
              str(out_mp4),
          ],
          text=True,
      )
      stream = json.loads(raw)["streams"][0]
      self.assertEqual(stream["codec_name"], "h264")
      self.assertEqual(stream["profile"], "High")
      self.assertEqual(stream["width"], 3840)
      self.assertEqual(stream["height"], 2160)
      self.assertEqual(stream["color_range"], "tv")
      self.assertEqual(stream["color_space"], "smpte170m")
      self.assertEqual(stream["color_transfer"], "smpte170m")
      self.assertEqual(stream["color_primaries"], "smpte170m")

  def test_native_raster_parity_against_rsvg_convert(self) -> None:
    if not has_native_rsvg():
      self.skipTest("In-process librsvg/Cairo unavailable on this host")
    wp = get_wallpaper("1-mercury")
    pal = load_theme("catppuccin")
    svg = wp.scene(0, pal)

    png_native = rasterize_svg_png(svg, width=640)
    self.assertTrue(png_native.startswith(b"\x89PNG\r\n\x1a\n"))
    raw_bgr0 = render_svg_raw_bgr0(svg, 640, 360)
    self.assertEqual(len(raw_bgr0), 640 * 360 * 4)

    png_cli = sp.check_output(["rsvg-convert", "-w", "640", "-h", "360"], input=svg)
    ref_bgr0 = sp.check_output(
        [
            "ffmpeg", "-v", "error",
            "-f", "image2pipe", "-c:v", "png", "-i", "-",
            "-f", "rawvideo", "-pix_fmt", "bgr0", "-",
        ],
        input=png_cli,
    )
    self.assertEqual(len(raw_bgr0), len(ref_bgr0))
    # Sample every 16th pixel across RGB channels for fast parity check.
    total = 0
    count = 0
    for i in range(0, len(raw_bgr0), 64):
      total += abs(raw_bgr0[i] - ref_bgr0[i]) + abs(raw_bgr0[i + 1] - ref_bgr0[i + 1]) + abs(raw_bgr0[i + 2] - ref_bgr0[i + 2])
      count += 3
    mean_diff = total / count
    self.assertLess(mean_diff, 1.5, f"Mean RGB diff vs rsvg-convert too high: {mean_diff:.3f}")

  def test_dual_output_animated_sky_and_live_layers(self) -> None:
    wp = get_wallpaper("1-mercury")
    pal = load_theme("catppuccin")
    encoder, dev = resolve_encoder("auto")
    with tempfile.TemporaryDirectory() as tmp:
      out_mp4 = Path(tmp) / "1-mercury.mp4"
      portrait_mp4 = Path(tmp) / ".solar-portraits" / "1-mercury.mp4"
      # Sample opposite phases in two frames. A loop assembled from a
      # moving crop on a frozen backdrop would pass a centre-only check.
      scene = wp.scene
      with mock.patch.object(wp, "scene", side_effect=lambda f, p: scene(f * FLOW_FRAMES / 2, p)):
        build_loop_mp4(
            wp, pal, out_mp4,
            workers=1, frames=2, encoder=encoder, vaapi_device=dev,
            portrait_out=portrait_mp4, gop=24,
        )
      for path_p, exp_w, exp_h in ((out_mp4, 3840, 2160), (portrait_mp4, 1600, 1600)):
        self.assertTrue(path_p.is_file())
        raw = sp.check_output(
            [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height,nb_frames,color_range,color_space,color_transfer,color_primaries",
                "-of", "json", str(path_p),
            ],
            text=True,
        )
        stream = json.loads(raw)["streams"][0]
        self.assertEqual((stream["width"], stream["height"]), (exp_w, exp_h))
        self.assertEqual(int(stream["nb_frames"]), 2)
        self.assertEqual(stream["color_range"], "tv")
        self.assertEqual(stream["color_space"], "smpte170m")

      bg_png = portrait_mp4.with_name("1-mercury-bg.png")
      self.assertTrue(bg_png.is_file())
      bg_info = json.loads(
          sp.check_output(
              [
                  "ffprobe", "-v", "error", "-select_streams", "v:0",
                  "-show_entries", "stream=width,height",
                  "-of", "json", str(bg_png),
              ],
              text=True,
          )
      )["streams"][0]
      self.assertEqual((bg_info["width"], bg_info["height"]), (3840, 2160))

      # The gas fills the left panel. The fixed stars and guide lines need
      # a transparent right panel so the shader can composite them over it.
      atlas = portrait_mp4.with_name("1-mercury-flow.png")
      info = sp.check_output([
          "ffprobe", "-v", "error", "-show_entries", "stream=width,height,pix_fmt",
          "-of", "csv=p=0", str(atlas),
      ], text=True)
      self.assertEqual(info.strip(), "7680,2160,rgba")

      # Check the clear band shared by the crop and the full sky.
      row = sp.check_output(
          [
              "ffmpeg", "-v", "error", "-i", str(out_mp4),
              "-frames:v", "1", "-vf", "crop=40:2:1100:1080",
              "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
          ]
      )
      outer = row[:3]
      inner = row[39 * 3:40 * 3]
      diff = max(abs(a - b) for a, b in zip(outer, inner))
      self.assertLessEqual(diff, 1, f"Visible seam at x=1120 overlay edge: outer={tuple(outer)} inner={tuple(inner)}")

      # The upper left is open sky. Check a patch of the lower-left dust arm
      # in the encoded output so a single star cannot stand in for the plate.
      arm = sp.check_output(
          [
              "ffmpeg", "-v", "error", "-i", str(out_mp4),
              "-frames:v", "2", "-vf", "crop=480:360:528:1220,scale=120:90",
              "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
          ]
      )
      from solar.theme import hex_to_rgb
      void_rgb = hex_to_rgb(pal.void)
      size = 120 * 90 * 3
      self.assertEqual(len(arm), 2 * size)
      delta = sum(abs(a-b) for a, b in zip(arm[:size], arm[size:])) / size
      self.assertGreater(delta, .8)
      painted = sum(
          max(abs(a - b) for a, b in zip(arm[i:i+3], void_rgb)) > 12
          for i in range(0, len(arm), 3)
      )
      self.assertGreater(painted, .24 * len(arm) / 3)

  def test_install_copies_portrait_when_present(self) -> None:
    pal = load_theme("catppuccin")
    wp = get_wallpaper("1-mercury")
    with tempfile.TemporaryDirectory() as tmp:
      src = Path(tmp) / "src"
      dst = Path(tmp) / "dst"
      (src / "loops" / ".solar-portraits").mkdir(parents=True)
      (src / "1-mercury.webp").write_bytes(b"RIFFfake")
      (src / "loops" / "1-mercury.mp4").write_bytes(b"loopdata")
      (src / "loops" / ".solar-portraits" / "1-mercury.mp4").write_bytes(b"portraitdata")
      (src / "loops" / ".solar-portraits" / "1-mercury-bg.png").write_bytes(b"bgpngdata")
      (src / "loops" / ".solar-portraits" / "1-mercury-flow.png").write_bytes(b"layers")
      with mock.patch("solar.install.shutil.which", return_value=None):
        install_wallpapers([wp], pal, src, dest_root=dst, write_hash=False, refresh_cache=False)
      self.assertEqual((dst / "loops" / ".solar-portraits" / "1-mercury.mp4").read_bytes(), b"portraitdata")
      self.assertEqual((dst / "loops" / ".solar-portraits" / "1-mercury-bg.png").read_bytes(), b"bgpngdata")
      self.assertEqual((dst / "loops" / ".solar-portraits" / "1-mercury-flow.png").read_bytes(), b"layers")

  def test_iframe_baseline_offset_calibration(self) -> None:
    from solar.verify import iframe_baseline_offset

    # Single-keyframe archival stream keeps offset strictly 0.0.
    self.assertEqual(iframe_baseline_offset(lambda k: 1.0, {0}, 192, 2304), 0.0)

    # Periodic interior keyframes calibrate the exact quantization bump.
    kfs = set(range(0, 2304, 48))
    bump = 0.14
    fn = lambda k: 0.50 + (bump if k % 48 == 0 else 0.0)
    self.assertAlmostEqual(iframe_baseline_offset(fn, kfs, 192, 2304), bump, places=6)

    # Excessive I-frame quantization jump is rejected.
    fn_bad = lambda k: 0.50 + (0.80 if k % 48 == 0 else 0.0)
    with self.assertRaises(ValueError):
      iframe_baseline_offset(fn_bad, kfs, 192, 2304, max_allowed=0.45)


if __name__ == "__main__":
  unittest.main()
