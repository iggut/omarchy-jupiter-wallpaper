"""Base contract and shared timing constants for all Solar System wallpapers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import TYPE_CHECKING

from .intro import default_intro_params
from .sky import star_field
from .svg import SvgIds, render_medallion_frame

if TYPE_CHECKING:
  from .theme import ThemePalette

FPS = 24
FAST_FRAMES = 8 * FPS    # Moons, stars, vortices, solar flares (8 s)
LOOP_FRAMES = 16 * FPS   # Atmospheric / orbital full cycle (16 s)
INTRO_FPS = 30
INTRO_FRAMES = 165       # 5.5 s one-shot start animation
RADIUS = 222


class PlanetWallpaper(ABC):
  """Common interface for every solo planet and the combined Solar System."""

  index: int
  slug: str
  stem: str
  title: str
  status: str = "scaffold"  # "production" or "scaffold"
  subtitle: str = ""

  # Medallion pose & stars
  fast_frames: int = FAST_FRAMES
  loop_frames: int = LOOP_FRAMES
  moon_frames: int = 0
  axial_tilt_deg: float = -9.0
  oblate: float = 1.0
  stars: tuple[tuple[float, float, float], ...] = ()
  companion_count: int = 0
  companion_order: tuple[int, ...] = ()

  # Combined Solar System (orrery) placement metadata
  orrery_radius: float = 16.0
  orrery_orbit_rx: float = 100.0
  orrery_orbit_ry: float = 42.0
  orrery_orbits_per_loop: int = 1
  orrery_phase_deg: float = 0.0

  @property
  def surface_frames(self) -> int:
    """Native frame units per turn, scaled by geometry.surface_frame."""
    return self.loop_frames

  @abstractmethod
  def render_body(
      self,
      f_fast: float,
      f_slow: float,
      palette: ThemePalette,
      *,
      detail: str = "full",
      id_prefix: str = "",
      anim: dict | None = None,
  ) -> str:
    """Return self-contained SVG markup for the planet centered at (0, 0) with radius RADIUS."""

  def render_emissive(
      self,
      f_fast: float,
      f_slow: float,
      palette: ThemePalette,
      *,
      detail: str = "hero",
      id_prefix: str = "",
      sun=None,
  ) -> str:
    """Optional post-lighting emissive layer drawn above the terminator and below the limb outline."""
    return ""

  def render_companions(
      self,
      f_fast: float,
      palette: ThemePalette,
      *,
      anim: dict | None = None,
      id_prefix: str = "",
  ) -> str:
    return ""

  def render_stars(
      self,
      f_fast: float,
      palette: ThemePalette,
      *,
      anim: dict | None = None,
  ) -> str:
    from math import tau

    w = tau * f_fast / self.fast_frames
    return star_field(self.stars, palette, SvgIds("inner_"), w,
                      None if anim is None else anim["stars"])

  def solo_layers(self, fast, slow, palette, anim):
    return (self.render_body(fast, slow, palette, anim=anim),
            self.render_companions(fast, palette, anim=anim))

  def draw_frame(
      self,
      f_fast: float,
      f_slow: float,
      palette: ThemePalette,
      anim: dict | None = None,
  ) -> bytes:
    """Render continuous (unwrapped) dual-clock loop time so seam tests catch discontinuities."""
    ids = SvgIds()
    if anim is not None and anim.get("disc", 1.0) <= 0:
      return render_medallion_frame(palette, "", "", "", disc_scale=anim["disc"], ids=ids)
    body, companions = self.solo_layers(f_fast, f_slow, palette, anim)
    stars = self.render_stars(f_fast, palette, anim=anim)
    dy = 0.0 if anim is None else anim["dy"]
    pt = (
        f"translate(960 743) rotate({self.axial_tilt_deg:g})"
        if anim is None
        else f"translate(960 {743 + dy:.2f}) rotate({self.axial_tilt_deg:g})"
    )
    return render_medallion_frame(
        palette,
        body,
        companions,
        stars,
        planet_transform=pt,
        disc_scale=None if anim is None else anim["disc"],
        ids=ids,
    )

  def scene(self, f: float, palette: ThemePalette, anim: dict | None = None) -> bytes:
    return self.draw_frame(f % self.fast_frames, f % self.loop_frames, palette, anim)

  def intro_params(self, k: int) -> dict:
    order = list(self.companion_order) if self.companion_order else list(range(self.companion_count))
    return default_intro_params(k, self.companion_count, order, n_stars=len(self.stars))

  def intro_frame(self, k: int, palette: ThemePalette) -> bytes:
    # Run the real simulation through the shot, arriving at frame zero
    # without a last-frame cut or stretching the 24 fps loop to 30 fps.
    lf = (k - (INTRO_FRAMES - 1)) * (FPS / INTRO_FPS)
    return self.scene(lf, palette, self.intro_params(k))

  def verify_extra(self, video_path: Path) -> None:
    """Optional wallpaper-specific decoded video verification hook."""
    return None
