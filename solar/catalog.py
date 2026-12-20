"""Registry of all Solar System wallpapers (8 solo planets + combined orrery)."""

from __future__ import annotations

from .base import PlanetWallpaper
from .planets.earth import EarthWallpaper
from .planets.jupiter import JupiterWallpaper
from .planets.mars import MarsWallpaper
from .planets.mercury import MercuryWallpaper
from .planets.neptune import NeptuneWallpaper
from .planets.saturn import SaturnWallpaper
from .planets.solar_system import SolarSystemWallpaper
from .planets.uranus import UranusWallpaper
from .planets.venus import VenusWallpaper

CATALOG: tuple[PlanetWallpaper, ...] = (
    MercuryWallpaper(),
    VenusWallpaper(),
    EarthWallpaper(),
    MarsWallpaper(),
    JupiterWallpaper(),
    SaturnWallpaper(),
    UranusWallpaper(),
    NeptuneWallpaper(),
    SolarSystemWallpaper(),
)

_BY_KEY: dict[str, PlanetWallpaper] = {}
for _wp in CATALOG:
  _BY_KEY[_wp.slug] = _wp
  _BY_KEY[_wp.stem] = _wp
  _BY_KEY[str(_wp.index)] = _wp


def list_wallpapers() -> tuple[PlanetWallpaper, ...]:
  return CATALOG


def get_wallpaper(target: str) -> PlanetWallpaper:
  key = target.strip().lower()
  if key not in _BY_KEY:
    valid = ", ".join(wp.stem for wp in CATALOG)
    raise KeyError(f"Unknown wallpaper {target!r}. Available: {valid}")
  return _BY_KEY[key]


def resolve_targets(target: str) -> list[PlanetWallpaper]:
  tokens = [tok.strip() for tok in target.split(",")]
  if not tokens or any(not tok for tok in tokens):
    valid = ", ".join(wp.stem for wp in CATALOG)
    raise KeyError(f"Empty wallpaper target in {target!r}. Available: all, {valid}")
  resolved: list[PlanetWallpaper] = []
  seen: set[str] = set()
  for tok in tokens:
    if tok.lower() == "all":
      for wp in CATALOG:
        if wp.stem not in seen:
          resolved.append(wp)
          seen.add(wp.stem)
    else:
      wp = get_wallpaper(tok)
      if wp.stem not in seen:
        resolved.append(wp)
        seen.add(wp.stem)
  return resolved
