"""Exercise the live player's camera math without a running desktop."""

from __future__ import annotations

import ctypes as c
from math import tau
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from solar.base import FPS, RADIUS
from solar.catalog import list_wallpapers
from solar.geometry import SYSTEM_FRAMES, planet_position
from solar.nebula import FLOW_FRAMES
from solar.orbits import SCALES

ROOT = Path(__file__).resolve().parents[1]


class Pose(c.Structure):
  _fields_ = [(name, c.c_double) for name in ("ax", "ay", "cx", "cy", "zoom", "progress", "portrait_scale")]


@unittest.skipUnless(shutil.which("cc"), "C compiler needed for the optional live camera")
class LiveCameraTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    tmp = tempfile.TemporaryDirectory()
    cls.addClassCleanup(tmp.cleanup)
    build = Path(tmp.name)
    layout = subprocess.check_output([sys.executable, "-m", "live.generate"], cwd=ROOT)
    (build / "layout.h").write_bytes(layout)
    lib = build / "flight.so"
    subprocess.run(
        ["cc", "-shared", "-fPIC", "-I", str(ROOT / "live"), "-I", str(build),
         "-x", "c", "-", "-o", str(lib), "-lm"],
        input=b"""
          #define SOLAR_RENDER
          #include "flight.h"
          double sky_period(void) { return flow_period; }
          struct cam_pose pose(int p, double pts, double t) {
              return camera_pose_for(p, pts, t);
          }
          int advance(int p, int target, double dt, double *t, double *v) {
              return camera_advance(p, target, dt, t, v);
          }
        """,
        check=True,
    )
    cls.flight = c.CDLL(str(lib))
    cls.flight.sky_period.restype = c.c_double
    cls.flight.pose.argtypes = [c.c_int, c.c_double, c.c_double]
    cls.flight.pose.restype = Pose
    cls.flight.advance.argtypes = [c.c_int, c.c_int, c.c_double, c.POINTER(c.c_double), c.POINTER(c.c_double)]

  def test_anchors_and_radii_agree_with_the_rendered_overview(self):
    for i, planet in enumerate(list_wallpapers()[:8]):
      for frame in (0, 137, 1000, SYSTEM_FRAMES - 1):
        x, y, radius, _ = planet_position(i, tau * frame / SYSTEM_FRAMES)
        for t in (0., .23, .52, .8, 1.):
          with self.subTest(planet=planet.slug, frame=frame, t=t):
            pose = self.flight.pose(i + 1, frame / FPS, t)
            self.assertAlmostEqual(pose.ax, 2 * x)
            self.assertAlmostEqual(pose.ay, 2 * y)
            self.assertAlmostEqual(radius * pose.zoom, RADIUS * SCALES[planet.slug] * pose.portrait_scale)
            if t == 0:
              self.assertEqual(pose.progress, 0)
              self.assertEqual(pose.zoom, 1)
              self.assertAlmostEqual(pose.ax - pose.cx, 1920)
              self.assertAlmostEqual(pose.ay - pose.cy, 1080)
            if t == 1:
              self.assertEqual(pose.progress, 1)
              self.assertEqual((pose.cx, pose.cy), (0, 0))
              self.assertAlmostEqual(pose.portrait_scale, 1)

  def test_reversal_and_retarget_keep_the_same_portrait_until_overview(self):
    for hz in (60, 144):
      for initial, first, next_target, expected in ((1, 9, 6, 6), (0, 6, 9, 9), (0, 6, 8, 9)):
        t, v = c.c_double(initial), c.c_double(0)
        for step in range(hz * 3):
          target = first if step < hz // 2 else next_target
          prior_t, prior_v = t.value, v.value
          arrived = self.flight.advance(6, target, 1 / hz, t, v)
          self.assertLess(abs(t.value - prior_t), 1 / hz)
          self.assertLessEqual(abs(v.value - prior_v), 10 / hz + 1e-10)
          if arrived:
            break
        self.assertGreater(step, hz // 2)
        self.assertEqual(arrived, expected)
        self.assertEqual(t.value, 0 if expected == 9 else 1)

  def test_compact_sky_uses_the_portrait_clock_and_same_period_as_the_full_video(self):
    period = self.flight.sky_period()
    self.assertEqual(period * FPS, FLOW_FRAMES)
    self.assertEqual(SYSTEM_FRAMES % FLOW_FRAMES, 0)
    cam_h = (ROOT / "live" / "camera.h").read_text(encoding="utf-8")
    self.assertIn("fmod(camera.portrait_fbo.pts, flow_period)", cam_h)

  @unittest.skipUnless(shutil.which("glslangValidator"), "Optional GLSL validator unavailable")
  def test_sky_shader_compiles_for_both_live_gl_contexts(self):
    shader = (ROOT / "live" / "camera.glsl").read_text(encoding="utf-8")
    for header in ("#version 150\n", "#version 300 es\nprecision highp float;\n"):
      with self.subTest(version=header.splitlines()[0]):
        subprocess.run(["glslangValidator", "--stdin", "-S", "frag"],
                       input=header + shader, text=True, check=True)

  def test_layered_sky_uses_two_independent_4k_textures(self):
    cam_h = (ROOT / "live" / "camera.h").read_text(encoding="utf-8")
    shader = (ROOT / "live" / "camera.glsl").read_text(encoding="utf-8")
    self.assertIn("glPixelStorei(GL_UNPACK_ROW_LENGTH, row_pixels)", cam_h)
    self.assertIn("glPixelStorei(GL_UNPACK_ROW_LENGTH, row_length)", cam_h)
    self.assertIn("camera_sky_texture(rgba + 4*w, w, h)", cam_h)
    self.assertIn("texture(inkTex, uv)", shader)

  def test_backdrop_loader_and_shader_guards(self):
    cam_h = (ROOT / "live" / "camera.h").read_text(encoding="utf-8")
    self.assertIn("int failed_view;", cam_h)
    self.assertIn("bg_loader.failed_view = job->view;", cam_h)
    self.assertIn("bg_loader.failed_view == view", cam_h)
    cam_glsl = (ROOT / "live" / "camera.glsl").read_text(encoding="utf-8")
    self.assertIn("smoothstep(vec2(0.0), 2.0 / backdropSize, uv)", cam_glsl)
    self.assertIn("smoothstep(vec2(0.0), 2.0 / portraitSize, uv)", cam_glsl)
