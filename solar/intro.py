"""Easing curves and start-intro parameter schedules matching Omarchy intros."""

from __future__ import annotations

from math import cos, pi


def clamp(t: float) -> float:
  return 0.0 if t <= 0.0 else 1.0 if t >= 1.0 else t


def spring(t: float) -> float:
  t = clamp(t)
  return 1.0 - (1.0 - t) ** 4 * cos(3.0 * pi * t)


def back_out(t: float, s: float) -> float:
  t = clamp(t)
  return 1.0 + (s + 1.0) * (t - 1.0) ** 3 + s * (t - 1.0) ** 2


def default_intro_params(k: int, n_companions: int, order: list[int], n_stars: int = 5) -> dict:
  """Canonical 165-frame planet intro matching ``outputs/intro.py`` exactly."""
  disc = spring((k - 6) / 30.0)
  dy = 470.0 * (1.0 - back_out((k - 30) / 26.0, 1.4))
  ts = clamp((k - 48) / 22.0)
  storm = max(0.0, back_out(ts, 2.2))
  spin = -((1.0 - ts) ** 3) * 300.0
  sprites = [0.0] * n_companions
  step = 3.5 if n_companions >= 8 else (42.0 / max(1, n_companions))
  for j, idx in enumerate(order):
    sprites[idx] = max(0.0, back_out((k - (52.0 + step * j)) / 14.0, 2.4))
  stars = [max(0.0, back_out((k - (96.0 + 4.0 * i)) / 12.0, 3.0)) for i in range(n_stars)]
  curtains = back_out(k / 32.0, 1.15)
  astro = max(0.0, spring((k - 10.0) / 34.0))
  compass = clamp((k - 62.0) / 28.0)
  return {
      "disc": disc,
      "dy": dy,
      "storm": storm,
      "spin": spin,
      "sprites": sprites,
      "stars": stars,
      "curtains": curtains,
      "astro": astro,
      "compass": compass,
  }


def orrery_intro_params(k: int, n_planets: int = 8, n_stars: int = 14) -> dict:
  """Reveal the stardust, orbits, Sun, planets and stars over 165 frames."""
  dust = back_out(k / 28.0, 1.2)
  stage = spring((k - 8) / 30.0)
  sun = max(0.0, back_out((k - 20) / 26.0, 2.0))
  planets = [max(0.0, back_out((k - (36.0 + 5.5 * i)) / 18.0, 2.3)) for i in range(n_planets)]
  star_step = 42.0 / max(1, n_stars)
  stars = [max(0.0, back_out((k - (86.0 + star_step * i)) / 14.0, 2.8)) for i in range(n_stars)]
  return {
      "dust": dust,
      "stage": stage,
      "sun": sun,
      "planets": planets,
      "stars": stars,
  }
