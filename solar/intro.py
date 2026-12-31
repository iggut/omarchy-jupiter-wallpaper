"""Easing curves and start-intro parameter schedules matching Omarchy intros."""

from __future__ import annotations


def clamp(t: float) -> float:
  return 0.0 if t <= 0.0 else 1.0 if t >= 1.0 else t


def ease(t: float) -> float:
  """Quintic easing with zero speed and acceleration at both endpoints."""
  t = clamp(t)
  return t * t * t * (10 + t * (-15 + 6 * t))


def default_intro_params(k: int, n_companions: int, order: list[int], n_stars: int = 5) -> dict:
  """Start close to a turning world, then pull back to its full observatory."""
  camera = (1 - ease((k + 24) / 166)) ** 2
  # Keep the rings and storms attached. Reveal satellites in orbital order
  # without scaling their silhouettes (or their shadows) up from nothing.
  moons = [1.] * n_companions
  for j, idx in enumerate(order):
    moons[idx] = ease((k - 8 - 38 * j / max(1, n_companions)) / 26)
  return {
      "camera": camera,
      "disc": 1 + 1.18 * camera,
      "dy": 0.,
      "exposure": ease(k / 21),
      "stroke": clamp(k / 41),
      "sky": ease((k - 9) / 65),
      "dust": clamp((k - 10) / 108),
      "astro": ease((k - 45) / 55),
      "compass": ease((k - 66) / 54),
      "sprites": moons,
      "stars": [ease((k - 40 - 53 * i / max(1, n_stars)) / 30) for i in range(n_stars)],
  }


def orrery_intro_params(k: int, n_planets: int = 8, n_stars: int = 14) -> dict:
  """Pull back from the Sun, painting the sky and tracing the orbits from inside out."""
  # The camera is already moving when the halo first catches the light.
  # The outer worlds come into frame before their moons and rings appear.
  arrivals = [20 + 8 * i for i in range(n_planets)]
  return {
      "camera": (1 - ease((k + 30) / 175)) ** 2,
      "sun": ease(k / 25),
      "dust": clamp((k - 2) / 88),
      "pinpricks": ease(k / 43),
      "belt": ease((k - 41) / 48),
      "orbits": [ease((k - start + 13) / 60) for start in arrivals],
      "planets": [ease((k - start) / 22) for start in arrivals],
      "moons": [ease((k - start - 6) / 27) for start in arrivals],
      "stars": [ease((k - 13 - 94 * i / max(1, n_stars)) / 32) for i in range(n_stars)],
  }
