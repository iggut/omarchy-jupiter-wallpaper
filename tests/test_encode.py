from __future__ import annotations

import json
import subprocess as sp
import tempfile
import unittest
from pathlib import Path

from solar.catalog import get_wallpaper
from solar.encode import (
    _build_encode_cmd,
    build_loop_mp4,
    clear_encoder_cache,
    detect_vaapi_device,
    resolve_encoder,
)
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


if __name__ == "__main__":
  unittest.main()
