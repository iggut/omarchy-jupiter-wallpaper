"""Mercury — world-class cratered iron-silicate world with sweeping sodium tail.

Features (matching Jupiter's flat-cutout + dry-brush standard):
- Continuous 360-degree 16 s eastward rotation via 3D unit-sphere
  ``SphereSurface`` with exact horizon clipping (zero chords or bowties).
- Callisto-grade multi-ring basins: Caloris Planitia (with radial Pantheon
  Fossae troughs), Rembrandt & Beethoven basins.
- Lobate thrust-fault scarps (Discovery, Enterprise & Beagle Rupes) pairing
  cast-shadow faces with crisp sunlit cliff crests.
- Multi-scale crescent-lit crater hierarchy: 8 terraced/central-peak hero
  craters, 22 medium craters, and 32 micro-pits (no polka-dot rings).
- Branching feathered ray craters: Kuiper, Debussy & Hokusai.
- Sweeping 3-layer gossamer exospheric sodium tail rippling off the nightside
  limb with 8 drifting resonant sodium sparkles (8 s fast clock).
"""

from __future__ import annotations

from math import cos, pi, sin, tau
from pathlib import Path
from statistics import median
import subprocess as sp

from ..base import FAST_FRAMES, LOOP_FRAMES, RADIUS, PlanetWallpaper
from ..svg import SvgIds, group, oval, path, pts_d, render_cut_grad
from ..surface import SphereSurface, limb_shading_svg
from ..theme import ThemePalette, mix


def _q(v: float) -> float:
  """Quantize floats to avoid signed-zero and IEEE-754 flip jitter at loop seams."""
  r = round(v, 8)
  return 0.0 if abs(r) < 1e-7 else r

STARS = (
    (712, 428, 5.4),
    (782, 344, 3.3),
    (894, 286, 3.0),
    (1042, 294, 3.6),
    (1148, 354, 4.9),
    (1214, 466, 3.9),
    (1182, 588, 4.8),
)

# Terraced/central-peak hero craters: (lon_deg, lat_deg, deg_r, tint_attr)
HERO_CRATERS = (
    (-92, -6, 8.2, "chalk"),
    (58, -10, 7.6, "chalk"),
    (-144, 38, 7.2, "chalk_mauve"),
    (14, 50, 7.0, "chalk"),
    (106, -16, 6.8, "chalk_mauve"),
    (-62, 46, 6.4, "chalk"),
    (160, 48, 6.6, "chalk_mauve"),
    (-16, -14, 6.2, "chalk"),
)

# Medium crescent-lit craters
MED_CRATERS = (
    (-122, 16, 4.8, "chalk_mauve"), (-108, 52, 5.0, "chalk"), (-48, 2, 4.4, "chalk"),
    (-32, 62, 4.8, "chalk"), (-6, 28, 3.8, "chalk_mauve"), (28, 12, 4.2, "chalk_mauve"),
    (44, 34, 5.2, "chalk"), (76, 46, 4.6, "chalk_mauve"), (88, 8, 4.2, "chalk"),
    (124, 32, 4.8, "chalk_mauve"), (142, 10, 4.4, "chalk"), (174, -6, 4.0, "chalk_mauve"),
    (-166, -12, 5.0, "chalk"), (-76, 22, 3.6, "chalk_mauve"), (-14, 40, 3.8, "chalk"),
    (36, 56, 4.2, "chalk_mauve"), (66, 20, 3.8, "chalk"), (116, 54, 4.4, "chalk_mauve"),
    (152, 26, 3.6, "chalk"), (-134, 60, 4.0, "chalk_mauve"), (4, 8, 3.4, "chalk"),
    (-156, 14, 4.0, "chalk_mauve"),
)

# Micro-pits for weathered Callisto-grade surface density
MICRO_PITS = tuple(
    (
        ((j * 53 + 17) % 360) - 180,
        -22 + ((j * 37) % 86),
        1.45 + 0.95 * ((j * 7) % 5) / 4.0,
        "chalk" if j % 3 == 0 else "chalk_mauve",
    )
    for j in range(32)
)


def _sodium_tail(w_fast: float, f_fast: float, pal: ThemePalette, ids: SvgIds) -> str:
  """Hypnotic 5-filament sinusoidal sodium plasma tail with coma glow & 12 resonant sparkles."""
  gid_coma = ids.i("na_coma")
  gid_outer = ids.i("na_tail_outer")
  gid_mid = ids.i("na_tail_mid")
  gid_core = ids.i("na_tail_core")
  defs = (
      f'<radialGradient id="{gid_coma}" gradientUnits="userSpaceOnUse" cx="848" cy="616" r="142">'
      f'<stop offset="0" stop-color="{pal.sun_core}" stop-opacity=".40"/>'
      f'<stop offset=".48" stop-color="{pal.gold}" stop-opacity=".20"/>'
      f'<stop offset="1" stop-color="{pal.peach}" stop-opacity="0"/>'
      "</radialGradient>"
      f'<linearGradient id="{gid_outer}" gradientUnits="userSpaceOnUse" x1="874" y1="620" x2="624" y2="536">'
      f'<stop offset="0" stop-color="{pal.peach}" stop-opacity=".46"/>'
      f'<stop offset=".42" stop-color="{pal.gold}" stop-opacity=".24"/>'
      f'<stop offset="1" stop-color="{pal.gold}" stop-opacity="0"/>'
      "</linearGradient>"
      f'<linearGradient id="{gid_mid}" gradientUnits="userSpaceOnUse" x1="864" y1="622" x2="646" y2="554">'
      f'<stop offset="0" stop-color="{pal.sun_core}" stop-opacity=".42"/>'
      f'<stop offset=".52" stop-color="{pal.gold}" stop-opacity=".18"/>'
      f'<stop offset="1" stop-color="{pal.sun_core}" stop-opacity="0"/>'
      "</linearGradient>"
      f'<linearGradient id="{gid_core}" gradientUnits="userSpaceOnUse" x1="858" y1="618" x2="672" y2="560">'
      f'<stop offset="0" stop-color="{pal.sun_core}" stop-opacity=".48"/>'
      f'<stop offset=".60" stop-color="{pal.peach}" stop-opacity=".20"/>'
      f'<stop offset="1" stop-color="{pal.sun_core}" stop-opacity="0"/>'
      "</linearGradient>"
  )
  out = [defs]
  coma_pulse = _q(0.86 + 0.14 * sin(w_fast))
  out.append(f'<circle cx="848" cy="616" r="142" fill="url(#{gid_coma})" fill-opacity="{coma_pulse:.3f}"/>')

  # 5 interweaving sinusoidal plasma filaments with calm Alfven waves
  filaments = (
      (0.0, 56.0, 9.0, 4.6, 0.0, 1, f"url(#{gid_outer})", 0.88),
      (-8.5, 34.0, 11.5, 6.2, 1.2, 1, f"url(#{gid_mid})", 0.72),
      (8.0, 30.0, 10.2, 5.8, 2.5, 1, f"url(#{gid_mid})", 0.66),
      (-2.5, 16.0, 7.6, 7.4, 3.7, 1, f"url(#{gid_core})", 0.74),
      (3.5, 12.0, 6.4, 8.2, 4.9, 1, pal.sun_core, 0.24),
  )
  for layer_idx, (y_off, spread, amp, freq, ph, mult, fill_url, base_op) in enumerate(filaments):
    top, bot = [], []
    n = 42
    for j in range(n + 1):
      u = j / n
      x = 876.0 - 252.0 * u
      wave = amp * (u ** 0.80) * sin(u * freq - mult * w_fast + ph)
      yc = 620.0 + y_off - 70.0 * (u ** 1.08) + wave
      h = (18.0 + spread * (u ** 0.68)) * (1.0 - 0.82 * (u ** 1.75))
      top.append((x, yc - h))
      bot.append((x, yc + h))
    shimmer = _q(0.84 + 0.16 * cos(w_fast + layer_idx * 1.1))
    out.append(path(pts_d(top + bot[::-1]), fill_url, _q(base_op * shimmer)))

  # 12 resonant sodium atom sparkles drifting calmly off the nightside limb (1 cycle / 8 s)
  for k in range(12):
    tp = (f_fast / FAST_FRAMES + k / 12.0) % 1.0
    x = 828.0 - 186.0 * tp
    spread_k = ((k * 5) % 12) / 11.0 - 0.5
    wave = 7.2 * tp * sin(tp * 5.8 - w_fast + k * 0.62)
    y = 602.0 - 58.0 * (tp ** 1.08) + spread_k * 52.0 * tp + wave
    r = _q((2.1 - 1.2 * tp) * (0.82 + 0.18 * sin(w_fast + k * 0.85)))
    op = _q(0.82 * (sin(pi * tp) ** 0.78))
    col = pal.sun_core if k % 3 == 0 else (pal.gold if k % 3 == 1 else pal.peach)
    out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{col}" fill-opacity="{op:.3f}"/>')
  return "".join(out)


def _mercury_surface(w_slow: float, pal: ThemePalette, detail: str) -> str:
  m = SphereSurface(w_slow, radius=RADIUS, ink=pal.ink, ejecta_core=pal.ejecta_core, axial_pitch_deg=14.0)

  # Subtle multi-layered volcanic smooth plains (Borealis, Suisei, Tir) vs intercrater highlands
  m.patch([(-175, 18), (-135, 58), (-78, 66), (-36, 40), (-58, 4), (-118, -8), (-165, -2)], pal.slate_3, 0.34)
  m.patch([(18, 2), (68, -14), (128, 8), (146, 48), (94, 62), (38, 44)], pal.chalk_dark, 0.44)
  m.patch([(-44, 52), (18, 68), (74, 58), (58, 30), (-6, 26)], pal.chalk_mid, 0.34)
  m.patch([(110, 26), (154, 62), (195, 44), (188, 12), (138, 4)], pal.slate_2, 0.32)
  # North polar Borealis Planitia shadow expanse
  m.patch([(-170, 72), (-90, 74), (0, 76), (90, 74), (170, 72), (120, 88), (-120, 88)], pal.chalk_dark, 0.38)

  # Callisto-grade multi-ring impact basins: Caloris, Rembrandt & Beethoven
  m.basin(-26, 26, 17.0, pal.chalk_mauve, pal.chalk, rings=(1.32, 1.72, 2.08), opacity=0.58)
  # Irregular Pantheon Fossae graben radiating from central Apollodorus crater
  if detail == "full":
    fossae = (
        (0.14, 2.4, 15.2, 0.12),
        (0.88, 3.0, 12.6, -0.09),
        (1.62, 2.2, 14.0, 0.08),
        (2.58, 3.4, 11.4, -0.11),
        (3.38, 2.6, 14.6, 0.10),
        (4.12, 3.2, 10.8, -0.07),
        (4.92, 2.5, 13.8, 0.09),
    )
    for ang, r0, r1, bend in fossae:
      mid_r = 0.5 * (r0 + r1)
      m.line(
          [
              (-26 + r0 * cos(ang), 26 + r0 * sin(ang)),
              (-26 + mid_r * cos(ang + bend), 26 + mid_r * sin(ang + bend) * 0.92),
              (-26 + r1 * cos(ang - bend * 0.4), 26 + r1 * sin(ang - bend * 0.4) * 0.90),
          ],
          1.45,
          pal.ink,
          0.42,
          steps=4,
      )
    m.crater(-26, 26, 2.8, pal.chalk, opacity=0.80)
  m.basin(136, -6, 13.0, pal.chalk_mid, pal.chalk, rings=(1.32, 1.74), opacity=0.56)
  m.basin(-118, 12, 11.2, pal.chalk_dark, pal.chalk_mauve, rings=(1.30, 1.66), opacity=0.54)

  # Lobate thrust-fault scarps: Discovery, Enterprise & Beagle Rupes
  m.scarp([(18, 4), (42, 22), (66, 36), (94, 48)], 6.4, pal.chalk, pal.ink, opacity=0.86)
  m.scarp([(-144, 42), (-108, 36), (-74, 48), (-44, 60)], 5.6, pal.chalk_mauve, pal.ink, opacity=0.84)
  if detail == "full":
    m.scarp([(112, 4), (132, 18), (156, 26), (176, 36)], 4.8, pal.chalk, pal.ink, opacity=0.78)

  # Multi-scale softened graphite-slate craters (no eyeball centers!)
  soft_floor = mix(pal.chalk_dark, pal.ink, 0.52)
  lrm_halo = mix(pal.ink, pal.slate_3, 0.35)
  for idx, (lo, la, dr, tint_attr) in enumerate(HERO_CRATERS if detail == "full" else HERO_CRATERS[:5]):
    tint = getattr(pal, tint_attr)
    if detail == "full" and idx % 2 == 0:
      # Low-reflectance graphite ejecta halo
      m.dab(lo, la, dr * 1.48, lrm_halo, 0.24, rough=0.14)
    m.crater(lo, la, dr, tint, floor_col=soft_floor, central_peak=False, terraced=True, opacity=0.84)
    if detail == "full" and dr >= 6.8:
      # Subtle off-center multi-peak ridge cluster instead of a centered eyeball dot
      m.dab(lo + dr * 0.16, la - dr * 0.10, dr * 0.16, tint, 0.62, rough=0.10)
      m.dab(lo - dr * 0.18, la + dr * 0.12, dr * 0.11, pal.chalk, 0.50, rough=0.12)
  for lo, la, dr, tint_attr in (MED_CRATERS if detail == "full" else MED_CRATERS[:8]):
    m.crater(lo, la, dr, getattr(pal, tint_attr), floor_col=soft_floor, central_peak=False, terraced=False, opacity=0.78)
  if detail == "full":
    for lo, la, dr, tint_attr in MICRO_PITS:
      m.crater(lo, la, dr, getattr(pal, tint_attr), floor_col=soft_floor, opacity=0.64)
    # Delicate secondary crater chains radiating from Caloris and Kuiper
    chains = (
        (-10, 34, 6, 4.2, 1.3),
        (-42, 16, -5, -3.5, 1.2),
        (44, 24, 5, 3.0, 1.15),
    )
    for lo0, la0, dlo, dla, cr in chains:
      for j in range(5):
        m.crater(lo0 + j * dlo, la0 + j * dla, cr * (1.0 - 0.12 * j), pal.chalk_mauve, floor_col=soft_floor, opacity=0.52)

  # Feathered branching rayed craters: Kuiper, Debussy & Hokusai
  m.ejecta(
      34, 20, 4.6, pal.blush_bright,
      [(-24, -8), (-16, -24), (7, -26), (26, -10), (22, 14), (4, 24), (-18, 18)],
  )
  if detail == "full":
    m.ejecta(
        -128, -4, 4.2, pal.blush_bright,
        [(-20, -10), (-11, -22), (11, -19), (22, -4), (17, 15), (-7, 19)],
    )
    m.ejecta(
        82, 54, 3.4, pal.frost,
        [(-16, -6), (-6, -16), (10, -14), (18, 2), (8, 14), (-12, 10)],
    )
  return "".join(m.ink)


class MercuryWallpaper(PlanetWallpaper):
  index = 1
  slug = "mercury"
  stem = "1-mercury"
  title = "Mercury"
  status = "production"
  subtitle = "Caloris & Pantheon Fossae, Discovery Rupes scarps, ray craters & sodium tail"
  loop_frames = 3 * LOOP_FRAMES
  axial_tilt_deg = -4.0
  stars = STARS

  orrery_radius = 11.0
  orrery_orbit_rx = 74.0
  orrery_orbit_ry = 31.0
  orrery_orbits_per_loop = 3
  orrery_phase_deg = 18.0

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
    ids = SvgIds(id_prefix)
    w_slow = tau * f_slow / self.loop_frames
    w_fast = tau * f_fast / FAST_FRAMES
    ball_id = ids.i("ball")
    p = render_cut_grad(palette, ids)
    regolith_hi = mix(palette.chalk_dark, palette.slate_2, 0.36)
    inner = f'<clipPath id="{ball_id}"><circle r="{RADIUS}"/></clipPath><g clip-path="url(#{ball_id})">'
    inner += oval(0, 0, RADIUS + 3, RADIUS + 3, palette.ink)
    inner += (
        f'<radialGradient id="{ids.i("mreg")}" gradientUnits="userSpaceOnUse" cx="70" cy="-90" r="248">'
        f'<stop offset="0" stop-color="{regolith_hi}" stop-opacity=".68"/>'
        f'<stop offset=".68" stop-color="{palette.ink}" stop-opacity=".86"/>'
        f'<stop offset="1" stop-color="{palette.ink}"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, RADIUS, ids.url("mreg"))
    )
    inner += _mercury_surface(w_slow, palette, detail)
    if detail == "full":
      glint = _q(0.68 + 0.18 * sin(w_fast))
      corona_op = _q(0.28 + 0.12 * cos(w_fast))
      inner += group(
          "rotate(-24)",
          f'<circle r="{RADIUS - 4}" fill="none" stroke="{palette.sun_core}" stroke-width="11" '
          f'stroke-dasharray="260 1200" stroke-dashoffset="-130" stroke-linecap="round" stroke-opacity="{corona_op:.3f}"/>'
          f'<circle r="{RADIUS - 2}" fill="none" stroke="{palette.sun_mid}" stroke-width="5" '
          f'stroke-dasharray="290 1200" stroke-dashoffset="-145" stroke-linecap="round" stroke-opacity="{glint:.3f}"/>',
      )
    inner += limb_shading_svg(RADIUS, palette, ids, "limb", max_op=0.72)
    return p + inner + "</g>"

  def draw_frame(
      self,
      f_fast: float,
      f_slow: float,
      palette: ThemePalette,
      anim: dict | None = None,
  ) -> bytes:
    from ..svg import render_medallion_frame

    ids = SvgIds()
    if anim is not None and anim.get("disc", 1.0) <= 0:
      return render_medallion_frame(palette, "", "", "", disc_scale=anim["disc"], ids=ids)
    w_fast = tau * f_fast / FAST_FRAMES
    tail = _sodium_tail(w_fast, f_fast, palette, ids)
    body = self.render_body(f_fast, f_slow, palette, detail="full", id_prefix="", anim=anim)
    stars = self.render_stars(f_fast, palette, anim=anim)
    dy = 0.0 if anim is None else anim["dy"]
    pt = f"translate(960 {743 + dy:.2f}) rotate({self.axial_tilt_deg:g})"
    medallion_svg = tail + group(pt, body)
    return render_medallion_frame(
        palette,
        "",
        "",
        stars,
        medallion_content_svg=medallion_svg,
        disc_scale=None if anim is None else anim["disc"],
        ids=ids,
    )

  def verify_extra(self, video_path: Path) -> None:
    def check_crop(name: str, crop: str, width: int, height: int, abs_tol: float = 0.30) -> None:
      size = width * height * 3
      pixels = sp.check_output([
          "ffmpeg", "-v", "error", "-i", str(video_path), "-vf",
          f"crop={crop}", "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
      ])
      if len(pixels) != self.loop_frames * size:
        raise ValueError(f"Expected {self.loop_frames} decoded frames for {name}")

      def change(k: int) -> float:
        a = ((k - 1) % self.loop_frames) * size
        b = (k % self.loop_frames) * size
        return sum(abs(pixels[a + i] - pixels[b + i]) for i in range(0, size, 3)) / (size // 3)

      for k in range(0, self.loop_frames, self.fast_frames):
        nearby = median(change(k + j) for j in range(-5, 6) if j)
        step = change(k)
        print(f"Mercury {name} RGB change at frame {k} {step:.3f}, nearby median {nearby:.3f}")
        if not ((nearby > 0 and 0.75 <= step / nearby <= 1.25) or abs(step - nearby) <= abs_tol):
          raise ValueError(f"Mercury {name} hesitates or jumps at frame {k} ({step:.3f} vs {nearby:.3f})")

    check_crop("Caloris/Surface", "420:260:1700:1140", 420, 260)
    check_crop("Sodium Tail", "260:220:1320:1120", 260, 220)
