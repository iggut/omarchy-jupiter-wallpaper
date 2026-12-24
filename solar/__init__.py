"""Procedural, Omarchy-themable Solar System wallpaper suite."""

from .base import FPS, FAST_FRAMES, INTRO_FPS, INTRO_FRAMES, LOOP_FRAMES, RADIUS, PlanetWallpaper
from .catalog import CATALOG, get_wallpaper, list_wallpapers
from .theme import ThemePalette, list_themes, load_theme

__version__ = "0.2.0"

__all__ = [
    "CATALOG",
    "FAST_FRAMES",
    "FPS",
    "INTRO_FPS",
    "INTRO_FRAMES",
    "LOOP_FRAMES",
    "RADIUS",
    "PlanetWallpaper",
    "ThemePalette",
    "__version__",
    "get_wallpaper",
    "list_themes",
    "list_wallpapers",
    "load_theme",
]
