"""Centralized XDG and Omarchy filesystem path resolution."""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SYSTEM_SHARE_DIR = Path("/usr/share/omarchy-solar-wallpapers")


def _env_path(name: str, fallback: Path) -> Path:
  value = os.environ.get(name)
  if value:
    return Path(value).expanduser()
  return fallback


def xdg_config_home() -> Path:
  return _env_path("XDG_CONFIG_HOME", Path.home() / ".config")


def xdg_state_home() -> Path:
  return _env_path("XDG_STATE_HOME", Path.home() / ".local" / "state")


def xdg_cache_home() -> Path:
  return _env_path("XDG_CACHE_HOME", Path.home() / ".cache")


def xdg_runtime_dir() -> Path:
  return _env_path("XDG_RUNTIME_DIR", Path("/tmp"))


def omarchy_path() -> Path:
  return _env_path("OMARCHY_PATH", Path("/usr/share/omarchy"))


def omarchy_theme_roots() -> list[Path]:
  """Return theme roots ordered from lowest to highest precedence."""
  candidates = [
      omarchy_path() / "themes",
      xdg_config_home() / "omarchy" / "themes",
  ]
  roots: list[Path] = []
  seen: set[Path] = set()
  for cand in candidates:
    if cand not in seen:
      roots.append(cand)
      seen.add(cand)
  return roots


def omarchy_current_dir() -> Path:
  return xdg_state_home() / "omarchy" / "current"


def omarchy_current_background() -> Path:
  return omarchy_current_dir() / "background"


def omarchy_backgrounds_dir(theme_slug: str) -> Path:
  return xdg_config_home() / "omarchy" / "backgrounds" / theme_slug


def default_build_dir(theme_slug: str) -> Path:
  return xdg_cache_home() / "omarchy" / "solar-wallpapers" / theme_slug


def default_preview_dir() -> Path:
  return xdg_cache_home() / "omarchy" / "solar-wallpapers" / "previews"


def solar_state_dir() -> Path:
  return xdg_state_home() / "omarchy" / "solar-wallpapers"


def system_hook_path() -> Path:
  return SYSTEM_SHARE_DIR / "hooks" / "50-solar-wallpapers"


def repo_hook_path() -> Path:
  return REPO_ROOT / "hooks" / "theme-set.d" / "50-solar-wallpapers"


def resolve_hook_path() -> Path:
  sys_hook = system_hook_path()
  if sys_hook.is_file():
    return sys_hook
  return repo_hook_path()


def is_system_install() -> bool:
  return system_hook_path().is_file() and not repo_hook_path().is_file()
