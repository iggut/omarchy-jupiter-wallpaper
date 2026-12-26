"""Installer for built Solar System wallpapers into Omarchy backgrounds."""

from __future__ import annotations

import os
import shutil
import subprocess as sp
from pathlib import Path

from . import __version__
from .base import PlanetWallpaper
from .catalog import list_wallpapers
from .paths import omarchy_backgrounds_dir, omarchy_current_background
from .theme import ThemePalette

HASH_FILENAME = ".solar-theme-hash"


def expected_hash(palette: ThemePalette) -> str:
  return f"{__version__}:{palette.raw_hash}"


def detect_active_solar_stem(valid_stems: set[str] | None = None) -> str | None:
  """Return the active solar wallpaper stem if Omarchy's current background matches."""
  bg_link = omarchy_current_background()
  if not bg_link.is_symlink() and not bg_link.exists():
    return None
  try:
    target = os.readlink(bg_link) if bg_link.is_symlink() else str(bg_link.resolve())
  except OSError:
    return None
  stem = Path(target).stem
  allowed = valid_stems if valid_stems is not None else {wp.stem for wp in list_wallpapers()}
  return stem if stem in allowed else None


def install_wallpapers(
    wallpapers: list[PlanetWallpaper],
    palette: ThemePalette,
    src_dir: Path,
    *,
    dest_root: Path | None = None,
    set_active: bool = False,
    write_hash: bool = True,
    refresh_cache: bool = True,
    dry_run: bool = False,
) -> list[str]:
  """Copy built WebP stills, MP4 loops, and MP4 intros into Omarchy's theme dir."""
  base = dest_root or omarchy_backgrounds_dir(palette.slug)
  loops_dir = base / "loops"
  intros_dir = base / "intros"
  actions: list[str] = []

  def _copy(src: Path, dst: Path) -> None:
    if not src.is_file():
      return
    actions.append(f"copy {src} -> {dst}")
    if not dry_run:
      dst.parent.mkdir(parents=True, exist_ok=True)
      tmp = dst.with_suffix(dst.suffix + ".tmp")
      shutil.copy2(src, tmp)
      tmp.replace(dst)

  if not dry_run:
    base.mkdir(parents=True, exist_ok=True)

  first_still: Path | None = None
  for wp in wallpapers:
    still_src = src_dir / f"{wp.stem}.webp"
    still_dst = base / f"{wp.stem}.webp"
    _copy(still_src, still_dst)
    if first_still is None and (still_src.is_file() or dry_run):
      first_still = still_dst

    _copy(src_dir / "loops" / f"{wp.stem}.mp4", loops_dir / f"{wp.stem}.mp4")
    _copy(src_dir / f"{wp.stem}.mp4", loops_dir / f"{wp.stem}.mp4")
    _copy(src_dir / "loops" / ".solar-portraits" / f"{wp.stem}.mp4", loops_dir / ".solar-portraits" / f"{wp.stem}.mp4")
    _copy(src_dir / "loops" / ".solar-portraits" / f"{wp.stem}-bg.png", loops_dir / ".solar-portraits" / f"{wp.stem}-bg.png")
    _copy(src_dir / "intros" / f"{wp.stem}.mp4", intros_dir / f"{wp.stem}.mp4")
    _copy(src_dir / f"{wp.stem}-intro.mp4", intros_dir / f"{wp.stem}.mp4")

  if write_hash:
    hash_file = base / HASH_FILENAME
    marker = expected_hash(palette)
    actions.append(f"write {hash_file} ({marker})")
    if not dry_run:
      tmp_hash = hash_file.with_suffix(hash_file.suffix + ".tmp")
      tmp_hash.write_text(marker + "\n", encoding="utf-8")
      tmp_hash.replace(hash_file)

  if shutil.which("omarchy"):
    if refresh_cache:
      actions.append("run omarchy theme bg cache")
      if not dry_run:
        sp.run(["omarchy", "theme", "bg", "cache"], check=False)
    if set_active and first_still is not None:
      actions.append(f"run omarchy theme bg set {first_still}")
      if not dry_run:
        sp.run(["omarchy", "theme", "bg", "set", str(first_still)], check=False)

  return actions
