from __future__ import annotations

import os
import shutil
import subprocess as sp
import tempfile
import time
import tomllib
import unittest
from pathlib import Path
from unittest import mock

from solar.catalog import get_wallpaper
from solar.install import HASH_FILENAME, expected_hash, install_wallpapers
from solar.theme import load_theme

REPO_ROOT = Path(__file__).resolve().parent.parent
CLI = str(REPO_ROOT / "bin/omarchy-solar")
HOOK = REPO_ROOT / "hooks/theme-set.d/50-solar-wallpapers"


class HookAndCliTests(unittest.TestCase):
  def test_shell_scripts_and_pkgbuild_syntax(self) -> None:
    self.assertTrue(HOOK.is_file())
    self.assertTrue(os.access(HOOK, os.X_OK))
    sp.check_call(["bash", "-n", str(HOOK)])
    sp.check_call(["bash", "-n", str(REPO_ROOT / "PKGBUILD")])
    sp.check_call(["bash", "-n", str(REPO_ROOT / "omarchy-solar-wallpapers.install")])

  def test_live_installer_entry_points(self) -> None:
    for name in ("build", "enable", "setup", "launch"):
      script = REPO_ROOT / "live" / name
      self.assertTrue(os.access(script, os.X_OK))
      sp.check_call(["bash", "-n", script])
    usage = sp.check_output([REPO_ROOT / "live/setup", "--help"], text=True)
    for action in ("install", "wallpapers", "build", "disable"):
      self.assertIn(action, usage)

  def test_release_version_and_media(self) -> None:
    from solar import __version__
    project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())["project"]
    self.assertEqual(project["version"], __version__)
    self.assertIn(f"pkgver={__version__}", (REPO_ROOT / "PKGBUILD").read_text().splitlines())
    manifest = (REPO_ROOT / "live/media.sha256").read_text().splitlines()
    parts = ("inner", "outer", "overview", "live")
    self.assertCountEqual([row[66:] for row in manifest], [f"catppuccin-{p}.tar" for p in parts])
    for row in manifest:
      self.assertRegex(row, r"^[0-9a-f]{64}  catppuccin-")

  def test_live_setup_rejects_bad_cached_media(self) -> None:
    from solar import __version__
    if os.geteuid() == 0:
      self.skipTest("Installer refuses root before reading media")
    with tempfile.TemporaryDirectory() as tmp:
      cache = Path(tmp) / "omarchy/solar-release" / f"v{__version__}"
      cache.mkdir(parents=True)
      (cache / "catppuccin-inner.tar").write_bytes(b"corrupt")
      # Never fall through to a real download if the release layout changes.
      curl = Path(tmp) / "curl"
      curl.write_text("#!/bin/sh\nexit 1\n")
      curl.chmod(0o755)
      result = sp.run([REPO_ROOT / "live/setup", "wallpapers"], cwd=tmp,
                      env={**os.environ, "XDG_CACHE_HOME": tmp, "XDG_CONFIG_HOME": tmp,
                           "PATH": f"{tmp}:{os.environ['PATH']}"},
                      capture_output=True, text=True)
      self.assertNotEqual(result.returncode, 0)
      self.assertIn("Checksum mismatch", result.stderr)
      self.assertFalse((Path(tmp) / "omarchy/backgrounds").exists())

  def test_makepkg_printsrcinfo_if_available(self) -> None:
    if shutil.which("makepkg") is None:
      self.skipTest("makepkg not installed")
    out = sp.check_output(["makepkg", "--printsrcinfo"], cwd=REPO_ROOT, text=True)
    self.assertIn("pkgname = omarchy-solar-wallpapers", out)
    self.assertIn("depends = librsvg", out)
    self.assertIn("depends = ffmpeg", out)

  def test_cli_list_themes_hash_active_stem_and_xdg_cache(self) -> None:
    with tempfile.TemporaryDirectory() as tmp:
      root = Path(tmp)
      cfg = root / "config"
      state = root / "state"
      cache = root / "cache"
      omarchy_dir = root / "omarchy"
      theme_dir = omarchy_dir / "themes" / "sandbox-dark"
      cur_dir = state / "omarchy" / "current"
      theme_dir.mkdir(parents=True)
      cur_dir.mkdir(parents=True)
      (theme_dir / "colors.toml").write_text(
          'background = "#181a24"\nforeground = "#d8dce8"\naccent = "#7aa2f7"\nmagenta = "#bb9af7"\n',
          encoding="utf-8",
      )
      env = {
          **os.environ,
          "OMARCHY_PATH": str(omarchy_dir),
          "XDG_CONFIG_HOME": str(cfg),
          "XDG_STATE_HOME": str(state),
          "XDG_CACHE_HOME": str(cache),
      }

      out_list = sp.check_output([CLI, "list"], env=env, text=True)
      self.assertIn("5-jupiter", out_list)
      self.assertIn("9-solar-system", out_list)

      out_filtered = sp.check_output(
          [CLI, "list", "--targets", "5-jupiter,6-saturn", "--stems-only", "--exclude", "5-jupiter"],
          env=env,
          text=True,
      )
      self.assertEqual(out_filtered.strip(), "6-saturn")

      out_themes = sp.check_output([CLI, "themes"], env=env, text=True)
      self.assertIn("sandbox-dark", out_themes)

      out_hash = sp.check_output([CLI, "theme-hash", "--theme", "sandbox-dark", "--with-slug"], env=env, text=True).strip()
      slug, marker = out_hash.split("\t", 1)
      self.assertEqual(slug, "sandbox-dark")
      self.assertIn(":", marker)

      # Active solar stem detection
      bg_link = cur_dir / "background"
      bg_link.symlink_to("/nonexistent/6-saturn.webp")
      self.assertEqual(sp.check_output([CLI, "active-stem"], env=env, text=True).strip(), "6-saturn")
      bg_link.unlink()
      bg_link.symlink_to("/nonexistent/1-forest.jpg")
      self.assertEqual(sp.check_output([CLI, "active-stem"], env=env, text=True).strip(), "")

      # Default build output obeys XDG_CACHE_HOME (does not touch repo dist/)
      sp.check_call([CLI, "build", "1-mercury", "--theme", "sandbox-dark", "--svg-only"], env=env)
      expected_svg = cache / "omarchy" / "solar-wallpapers" / "sandbox-dark" / "svg" / "1-mercury.svg"
      self.assertTrue(expected_svg.is_file())

      # Dry-run install targets XDG_CONFIG_HOME
      out_install = sp.check_output(
          [CLI, "install", "5-jupiter", "--theme", "sandbox-dark", "--dry-run"],
          env=env,
          text=True,
      )
      self.assertIn("[dry-run]", out_install)
      self.assertIn(str(cfg / "omarchy" / "backgrounds" / "sandbox-dark" / HASH_FILENAME), out_install)
      self.assertFalse((cfg / "omarchy" / "backgrounds" / "sandbox-dark" / HASH_FILENAME).exists())

  def test_install_write_hash_and_cache_flags(self) -> None:
    pal = load_theme("catppuccin")
    wp = get_wallpaper("1-mercury")
    with tempfile.TemporaryDirectory() as tmp:
      src = Path(tmp) / "src"
      dst = Path(tmp) / "dst"
      src.mkdir()
      (src / "1-mercury.webp").write_bytes(b"RIFFfakewebp")

      with mock.patch("solar.install.shutil.which", return_value=None):
        install_wallpapers([wp], pal, src, dest_root=dst, write_hash=False, refresh_cache=False)
        self.assertTrue((dst / "1-mercury.webp").is_file())
        self.assertFalse((dst / HASH_FILENAME).exists())

        install_wallpapers([wp], pal, src, dest_root=dst, write_hash=True, refresh_cache=False)
        self.assertEqual((dst / HASH_FILENAME).read_text(encoding="utf-8").strip(), expected_hash(pal))

  def test_hook_active_first_end_to_end_sandbox(self) -> None:
    with tempfile.TemporaryDirectory() as tmp:
      root = Path(tmp)
      cfg = root / "config"
      state = root / "state"
      cache = root / "cache"
      runtime = root / "runtime"
      fake_bin = root / "bin"
      omarchy_dir = root / "omarchy"
      theme_dir = omarchy_dir / "themes" / "hook-test"
      cur_dir = state / "omarchy" / "current"
      for d in (cfg / "omarchy", state, cache, runtime, fake_bin, theme_dir, cur_dir):
        d.mkdir(parents=True)

      (theme_dir / "colors.toml").write_text(
          'background = "#181a24"\nforeground = "#d8dce8"\naccent = "#7aa2f7"\nmagenta = "#bb9af7"\n',
          encoding="utf-8",
      )
      (cur_dir / "theme.name").write_text("hook-test\n", encoding="utf-8")
      (cur_dir / "background").symlink_to("/nonexistent/5-jupiter.webp")

      stub_log = root / "stub.log"
      omarchy_stub = fake_bin / "omarchy"
      omarchy_stub.write_text(
          f"#!/usr/bin/env bash\necho \"omarchy $*\" >> {stub_log}\n",
          encoding="utf-8",
      )
      omarchy_stub.chmod(0o755)
      owe_stub = fake_bin / "owe"
      owe_stub.write_text(
          f"#!/usr/bin/env bash\necho \"owe $*\" >> {stub_log}\n",
          encoding="utf-8",
      )
      owe_stub.chmod(0o755)

      (cfg / "omarchy" / "solar-wallpapers.conf").write_text(
          "\n".join([
              f'OMARCHY_SOLAR_REPO="{REPO_ROOT}"',
              'OMARCHY_SOLAR_TARGETS="1-mercury,5-jupiter"',
              'OMARCHY_SOLAR_STILL_ONLY="1"',
          ]) + "\n",
          encoding="utf-8",
      )

      env = {
          **os.environ,
          "PATH": f"{fake_bin}:{os.environ['PATH']}",
          "OMARCHY_PATH": str(omarchy_dir),
          "XDG_CONFIG_HOME": str(cfg),
          "XDG_STATE_HOME": str(state),
          "XDG_CACHE_HOME": str(cache),
          "XDG_RUNTIME_DIR": str(runtime),
      }
      sp.check_call([str(HOOK), "hook-test"], env=env)

      bg_dir = cfg / "omarchy" / "backgrounds" / "hook-test"
      hash_file = bg_dir / HASH_FILENAME
      deadline = time.monotonic() + 30.0
      while time.monotonic() < deadline:
        if hash_file.is_file() and (bg_dir / "1-mercury.webp").is_file() and (bg_dir / "5-jupiter.webp").is_file():
          break
        time.sleep(0.2)

      self.assertTrue(hash_file.is_file(), "Hook did not finish writing .solar-theme-hash in time")
      self.assertTrue((bg_dir / "5-jupiter.webp").is_file())
      self.assertTrue((bg_dir / "1-mercury.webp").is_file())

      calls = stub_log.read_text(encoding="utf-8").splitlines()
      # Active wallpaper 5-jupiter.webp must be set BEFORE cache refresh on remaining targets.
      set_lines = [i for i, line in enumerate(calls) if "omarchy theme bg set" in line and "5-jupiter.webp" in line]
      self.assertTrue(set_lines, f"Expected active bg set for 5-jupiter.webp, got: {calls}")
      cache_lines = [i for i, line in enumerate(calls) if line == "omarchy theme bg cache"]
      self.assertTrue(cache_lines, f"Expected cache refresh, got: {calls}")
      self.assertLess(set_lines[0], cache_lines[0])

      # Re-running hook with fresh hash should exit immediately without spawning new stub calls.
      before_count = len(calls)
      sp.check_call([str(HOOK), "hook-test"], env=env)
      time.sleep(0.5)
      after_calls = stub_log.read_text(encoding="utf-8").splitlines()
      self.assertEqual(len(after_calls), before_count)


if __name__ == "__main__":
  unittest.main()
