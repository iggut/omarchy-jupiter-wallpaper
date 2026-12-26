"""Mercury — world-class cratered iron-silicate world with sweeping sodium tail.

Features (matching Jupiter's flat-cutout + dry-brush standard):
- Continuous 360-degree 96 s eastward rotation via 3D unit-sphere
  ``SphereSurface`` with exact horizon clipping and live solar lighting.
- Callisto-grade Caloris Planitia (broken Montes Caloris massif ring arcs,
  beveled Pantheon Fossae radial troughs, terraced Apollodorus hub, and smooth
  volcanic infill with ghost craters).
- Full-globe multi-ring basins: Rembrandt, Beethoven, Tolstoj & Rachmaninoff.
- Lobate thrust-fault scarps (Discovery, Enterprise, Beagle, Carnegie &
  Adventure Rupes) pairing cast-shadow faces with sunlit cliff crests.
- Softened graphite-slate crater hierarchy with off-center multi-peak ridges,
  low-reflectance halos, bright pyroclastic hollows, secondary crater chains,
  and branching feathered ray systems (Kuiper, Debussy, Hokusai & Basho).
- Sweeping gossamer 5-filament sodium plasma tail with coma glow and drifting
  resonant sparkles (8 s fast clock).
"""

from __future__ import annotations

from math import cos, pi, radians, sin, tau
from pathlib import Path

from ..base import FAST_FRAMES, RADIUS, PlanetWallpaper
from ..geometry import SYSTEM_FRAMES
from ..lighting import Sun
from ..orbits import orbit_frame
from ..surface import SphereSurface, limb_shading_svg
from ..svg import SvgIds, group, oval, path, pts_d, render_cut_grad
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

# Terraced hero craters: (lon_deg, lat_deg, deg_r, tint_attr)
HERO_CRATERS = (
    (-92, -6, 8.2, "chalk"),
    (58, -10, 7.6, "chalk"),
    (-144, 38, 7.2, "chalk_mauve"),
    (14, 50, 7.0, "chalk"),
    (106, -16, 6.8, "chalk_mauve"),
    (-62, 46, 6.4, "chalk"),
    (160, 48, 6.6, "chalk_mauve"),
    (-16, -14, 6.2, "chalk"),
    (-48, -36, 7.0, "chalk_mauve"),
    (118, -42, 6.6, "chalk"),
)

# Medium crescent-lit craters spanning northern and southern hemispheres
MED_CRATERS = (
    (-122, 16, 4.8, "chalk_mauve"), (-108, 52, 5.0, "chalk"), (-48, 2, 4.4, "chalk"),
    (-32, 62, 4.8, "chalk"), (-6, 28, 3.8, "chalk_mauve"), (28, 12, 4.2, "chalk_mauve"),
    (44, 34, 5.2, "chalk"), (76, 46, 4.6, "chalk_mauve"), (88, 8, 4.2, "chalk"),
    (124, 32, 4.8, "chalk_mauve"), (142, 10, 4.4, "chalk"), (174, -6, 4.0, "chalk_mauve"),
    (-166, -12, 5.0, "chalk"), (-76, 22, 3.6, "chalk_mauve"), (-14, 40, 3.8, "chalk"),
    (36, 56, 4.2, "chalk_mauve"), (66, 20, 3.8, "chalk"), (116, 54, 4.4, "chalk_mauve"),
    (152, 26, 3.6, "chalk"), (-134, 60, 4.0, "chalk_mauve"), (4, 8, 3.4, "chalk"),
    (-156, 14, 4.0, "chalk_mauve"), (-88, -32, 4.4, "chalk"), (16, -38, 4.6, "chalk_mauve"),
    (74, -44, 4.2, "chalk"), (-132, -38, 4.0, "chalk_mauve"),
)

# Micro-pits for weathered Callisto-grade surface density
MICRO_PITS = tuple(
    (
        ((j * 53 + 17) % 360) - 180,
        -48 + ((j * 37) % 120),
        1.35 + 0.95 * ((j * 7) % 5) / 4.0,
        "chalk" if j % 3 == 0 else "chalk_mauve",
    )
    for j in range(38)
)

# Subtle bright pyroclastic hollows (volatile-loss bright rims & floors)
HOLLOWS = (
    (-34, 21, 1.8), (-19, 31, 1.6), (-14, 20, 1.5),
    (132, -2, 2.0), (141, -11, 1.6), (-114, 15, 1.7),
)

# Ancient ghost craters buried in smooth volcanic plains
GHOST_CRATERS = (
    (-18, 36, 5.2), (-36, 16, 4.8), (128, -12, 4.5), (-102, 46, 5.4), (56, 42, 4.9),
)


def _sodium_tail(w_fast: float, f_fast: float, pal: ThemePalette, ids: SvgIds) -> str:
  """Hypnotic 5-filament sinusoidal sodium plasma tail with coma glow & 14 drifting sparkles."""
  gid_coma = ids.i("na_coma")
  gid_outer = ids.i("na_tail_outer")
  gid_mid = ids.i("na_tail_mid")
  gid_core = ids.i("na_tail_core")
  defs = (
      f'<radialGradient id="{gid_coma}" gradientUnits="userSpaceOnUse" cx="846" cy="616" r="148">'
      f'<stop offset="0" stop-color="{pal.sun_core}" stop-opacity=".46"/>'
      f'<stop offset=".42" stop-color="{pal.gold}" stop-opacity=".22"/>'
      f'<stop offset="1" stop-color="{pal.peach}" stop-opacity="0"/>'
      "</radialGradient>"
      f'<linearGradient id="{gid_outer}" gradientUnits="userSpaceOnUse" x1="876" y1="620" x2="612" y2="530">'
      f'<stop offset="0" stop-color="{pal.peach}" stop-opacity=".48"/>'
      f'<stop offset=".40" stop-color="{pal.gold}" stop-opacity=".24"/>'
      f'<stop offset="1" stop-color="{pal.gold}" stop-opacity="0"/>'
      "</linearGradient>"
      f'<linearGradient id="{gid_mid}" gradientUnits="userSpaceOnUse" x1="866" y1="622" x2="636" y2="548">'
      f'<stop offset="0" stop-color="{pal.sun_core}" stop-opacity=".44"/>'
      f'<stop offset=".50" stop-color="{pal.gold}" stop-opacity=".18"/>'
      f'<stop offset="1" stop-color="{pal.sun_core}" stop-opacity="0"/>'
      "</linearGradient>"
      f'<linearGradient id="{gid_core}" gradientUnits="userSpaceOnUse" x1="860" y1="618" x2="664" y2="556">'
      f'<stop offset="0" stop-color="{pal.sun_core}" stop-opacity=".54"/>'
      f'<stop offset=".56" stop-color="{pal.peach}" stop-opacity=".22"/>'
      f'<stop offset="1" stop-color="{pal.sun_core}" stop-opacity="0"/>'
      "</linearGradient>"
  )
  out = [defs]
  coma_pulse = _q(0.86 + 0.14 * sin(w_fast))
  out.append(f'<circle cx="846" cy="616" r="148" fill="url(#{gid_coma})" fill-opacity="{coma_pulse:.3f}"/>')

  filaments = (
      (0.0, 58.0, 9.2, 4.6, 0.0, 1, f"url(#{gid_outer})", 0.88),
      (-9.0, 36.0, 11.8, 6.2, 1.2, 1, f"url(#{gid_mid})", 0.72),
      (8.5, 31.0, 10.4, 5.8, 2.5, 1, f"url(#{gid_mid})", 0.66),
      (-2.5, 16.5, 7.6, 7.4, 3.7, 1, f"url(#{gid_core})", 0.78),
      (3.5, 11.5, 6.4, 8.2, 4.9, 1, pal.sun_core, 0.28),
  )
  for layer_idx, (y_off, spread, amp, freq, ph, mult, fill_url, base_op) in enumerate(filaments):
    top, bot = [], []
    n = 46
    for j in range(n + 1):
      u = j / n
      x = 876.0 - 262.0 * u
      wave = amp * (u ** 0.80) * sin(u * freq - mult * w_fast + ph)
      yc = 620.0 + y_off - 73.0 * (u ** 1.08) + wave
      h = (18.0 + spread * (u ** 0.66)) * (1.0 - 0.82 * (u ** 1.75))
      top.append((x, yc - h))
      bot.append((x, yc + h))
    shimmer = _q(0.84 + 0.16 * cos(w_fast + layer_idx * 1.1))
    out.append(path(pts_d(top + bot[::-1]), fill_url, _q(base_op * shimmer)))

  # 14 resonant sodium atom sparkles & micro-diamond glints drifting off the nightside limb
  for k in range(14):
    tp = (f_fast / FAST_FRAMES + k / 14.0) % 1.0
    x = 828.0 - 196.0 * tp
    spread_k = ((k * 5) % 14) / 13.0 - 0.5
    wave = 7.4 * tp * sin(tp * 5.8 - w_fast + k * 0.62)
    y = 602.0 - 60.0 * (tp ** 1.08) + spread_k * 56.0 * tp + wave
    r = _q((2.2 - 1.2 * tp) * (0.82 + 0.18 * sin(w_fast + k * 0.85)))
    op = _q(0.84 * (sin(pi * tp) ** 0.78))
    col = pal.sun_core if k % 3 == 0 else (pal.gold if k % 3 == 1 else pal.peach)
    if k % 4 == 0:
      out.append(
          group(
              f"translate({x:.2f} {y:.2f}) scale({r * 1.45:.3f})",
              f'<path fill="{col}" fill-opacity="{op:.3f}" '
              'd="M0 -1.3 Q.1 -.1 1 0 Q.1 .1 0 1.3 Q-.1 .1 -1 0 Q-.1 -.1 0 -1.3"/>',
          )
      )
    else:
      out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{col}" fill-opacity="{op:.3f}"/>')
  return "".join(out)


def _mercury_surface(w_slow: float, pal: ThemePalette, detail: str, sun: Sun) -> str:
  hero = detail == "hero"
  sa = radians(sun.angle)
  m = SphereSurface(
      w_slow,
      radius=RADIUS,
      ink=pal.ink,
      ejecta_core=pal.ejecta_core,
      axial_pitch_deg=14.0,
      sun_dir=(cos(sa), sin(sa)),
  )

  # Layered volcanic smooth plains (Borealis, Suisei, Tir, Sobkou) vs intercrater highlands
  m.patch([(-175, 18), (-135, 58), (-78, 66), (-36, 40), (-58, 4), (-118, -8), (-165, -2)], pal.slate_3, 0.36)
  m.patch([(18, 2), (68, -14), (128, 8), (146, 48), (94, 62), (38, 44)], pal.chalk_dark, 0.44)
  m.patch([(-44, 52), (18, 68), (74, 58), (58, 30), (-6, 26)], pal.chalk_mid, 0.36)
  m.patch([(110, 26), (154, 62), (195, 44), (188, 12), (138, 4)], pal.slate_2, 0.34)
  # Southern volcanic plains for full-globe coverage in the overview
  m.patch([(-140, -18), (-78, -26), (-22, -46), (-64, -64), (-128, -56)], pal.chalk_dark, 0.38)
  m.patch([(28, -24), (92, -32), (144, -52), (82, -68), (18, -52)], pal.slate_3, 0.32)
  # North & South polar shadow expanses
  m.patch([(-170, 72), (-90, 74), (0, 76), (90, 74), (170, 72), (120, 88), (-120, 88)], pal.chalk_dark, 0.40)

  # Subtle ancient buried ghost craters in the smooth volcanic plains
  if hero:
    for lo, la, dr in GHOST_CRATERS:
      m.dab(lo, la, dr, pal.chalk_mid, 0.16, rough=0.08)
      m._emit_chain_ribbon(
          m._cap_arc_chain(lo, la, dr * 0.96, 0.2, 2.3, n=12, rough=0.06, seed=lo),
          1.4, pal.chalk, 0.28, taper_pow=0.72,
      )
      m._emit_chain_ribbon(
          m._cap_arc_chain(lo, la, dr * 0.96, 3.6, 1.9, n=10, rough=0.06, seed=la),
          1.2, pal.ink, 0.26, taper_pow=0.72,
      )

  # Callisto-grade multi-ring impact basins: Caloris, Rembrandt, Beethoven, Tolstoj & Rachmaninoff
  m.basin(-26, 26, 17.2, pal.chalk_mauve, pal.chalk, rings=(1.32, 1.72, 2.08), opacity=0.62)
  if hero:
    # Broken dry-brush Montes Caloris massif ring arcs framing the basin rim
    for st, sp in ((0.2, 0.95), (1.45, 0.72), (2.45, 1.1), (3.85, 0.85), (5.05, 0.76)):
      m._emit_chain_ribbon(
          m._cap_arc_chain(-26, 26, 21.8, st, sp, n=14, rough=0.09, seed=st * 3.0),
          4.2, pal.blush_bright, 0.42, taper_pow=0.58,
      )
    # Beveled radial Pantheon Fossae spider troughs + terraced Apollodorus hub
    fossae = (
        (0.14, 2.4, 15.6, 0.12),
        (0.76, 2.8, 12.8, -0.09),
        (1.42, 2.2, 14.4, 0.08),
        (2.12, 3.2, 11.8, -0.11),
        (2.86, 2.6, 15.0, 0.10),
        (3.58, 3.0, 11.2, -0.07),
        (4.32, 2.5, 14.2, 0.09),
        (5.16, 2.8, 13.0, -0.08),
    )
    for ang, r0, r1, bend in fossae:
      mid_r = 0.5 * (r0 + r1)
      pts = [
          (-26 + r0 * cos(ang), 26 + r0 * sin(ang)),
          (-26 + mid_r * cos(ang + bend), 26 + mid_r * sin(ang + bend) * 0.92),
          (-26 + r1 * cos(ang - bend * 0.4), 26 + r1 * sin(ang - bend * 0.4) * 0.90),
      ]
      m.line(pts, 1.9, pal.ink, 0.48, steps=4)
      m.line([(lo + 0.5, la - 0.4) for lo, la in pts], 0.9, pal.chalk, 0.34, steps=4)
    m.crater(-26, 26, 3.1, pal.chalk, terraced=True, opacity=0.84)

  m.basin(136, -6, 13.2, pal.chalk_mid, pal.chalk, rings=(1.32, 1.74), opacity=0.58)
  m.basin(-118, 12, 11.4, pal.chalk_dark, pal.chalk_mauve, rings=(1.30, 1.66), opacity=0.56)
  if hero:
    m.basin(-14, -44, 10.6, pal.chalk_mid, pal.chalk_mauve, rings=(1.30, 1.68), opacity=0.52)
    m.basin(68, 40, 8.8, pal.slate_3, pal.blush_bright, rings=(1.38,), opacity=0.52)

  # Lobate thrust-fault scarps: Discovery, Enterprise, Beagle, Carnegie & Adventure Rupes
  m.scarp([(18, 4), (42, 22), (66, 36), (94, 48)], 6.6, pal.chalk, pal.ink, opacity=0.88)
  m.scarp([(-144, 42), (-108, 36), (-74, 48), (-44, 60)], 5.8, pal.chalk_mauve, pal.ink, opacity=0.86)
  if hero:
    m.scarp([(112, 4), (132, 18), (156, 26), (176, 36)], 5.0, pal.chalk, pal.ink, opacity=0.80)
    m.scarp([(-108, -26), (-78, -32), (-52, -22), (-26, -28)], 5.2, pal.chalk_mauve, pal.ink, opacity=0.78)
    m.scarp([(34, -36), (62, -40), (88, -28), (112, -32)], 4.8, pal.chalk, pal.ink, opacity=0.76)

  # Multi-scale softened graphite-slate craters (zero eyeball centers)
  soft_floor = mix(pal.chalk_dark, pal.ink, 0.52)
  lrm_halo = mix(pal.ink, pal.slate_3, 0.35)
  for idx, (lo, la, dr, tint_attr) in enumerate(HERO_CRATERS if hero else HERO_CRATERS[:5]):
    tint = getattr(pal, tint_attr)
    if hero and idx % 2 == 0:
      m.dab(lo, la, dr * 1.48, lrm_halo, 0.24, rough=0.14)
    m.crater(lo, la, dr, tint, floor_col=soft_floor, central_peak=False, terraced=True, opacity=0.86)
    if hero and dr >= 6.6:
      m.dab(lo + dr * 0.16, la - dr * 0.10, dr * 0.16, tint, 0.66, rough=0.10)
      m.dab(lo - dr * 0.18, la + dr * 0.12, dr * 0.11, pal.chalk, 0.54, rough=0.12)
  for lo, la, dr, tint_attr in (MED_CRATERS if hero else MED_CRATERS[:9]):
    m.crater(lo, la, dr, getattr(pal, tint_attr), floor_col=soft_floor, central_peak=False, terraced=False, opacity=0.78)
  if hero:
    for lo, la, dr, tint_attr in MICRO_PITS:
      m.crater(lo, la, dr, getattr(pal, tint_attr), floor_col=soft_floor, opacity=0.64)
    # Bright pyroclastic hollows unique to Mercury
    for lo, la, dr in HOLLOWS:
      m.dab(lo, la, dr * 1.4, pal.gold, 0.26, rough=0.18)
      m.dab(lo, la, dr, pal.ejecta_core, 0.72, rough=0.16)
    # Delicate secondary crater chains radiating from Caloris and Kuiper
    for lo0, la0, dlo, dla, cr in (
        (-10, 34, 6, 4.2, 1.3),
        (-42, 16, -5, -3.5, 1.2),
        (44, 24, 5, 3.0, 1.15),
    ):
      for j in range(5):
        m.crater(lo0 + j * dlo, la0 + j * dla, cr * (1.0 - 0.12 * j), pal.chalk_mauve, floor_col=soft_floor, opacity=0.54)

  # Feathered branching rayed craters: Kuiper, Debussy, Hokusai & Basho
  m.ejecta(
      34, 20, 4.6, pal.blush_bright,
      [(-24, -8), (-16, -24), (7, -26), (26, -10), (22, 14), (4, 24), (-18, 18)],
  )
  if hero:
    m.ejecta(
        -128, -4, 4.2, pal.blush_bright,
        [(-20, -10), (-11, -22), (11, -19), (22, -4), (17, 15), (-7, 19)],
    )
    m.ejecta(
        82, 54, 3.4, pal.frost,
        [(-16, -6), (-6, -16), (10, -14), (18, 2), (8, 14), (-12, 10)],
    )
    m.ejecta(
        -66, -28, 3.8, pal.gold,
        [(-18, -6), (-8, -18), (12, -16), (20, 2), (10, 16), (-14, 12)],
    )
  return "".join(m.ink)


class MercuryWallpaper(PlanetWallpaper):
  index = 1
  slug = "mercury"
  stem = "1-mercury"
  title = "Mercury"
  status = "production"
  subtitle = "Caloris & Pantheon Fossae, Discovery Rupes scarps, hollows, ray craters & sodium tail"
  loop_frames = SYSTEM_FRAMES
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
      detail: str = "hero",
      id_prefix: str = "",
      anim: dict | None = None,
      solar_lighting: bool = False,
      sun: Sun = Sun(-35, .55),
  ) -> str:
    ids = SvgIds(id_prefix)
    hero = detail in ("hero", "full")
    w_slow = tau * f_slow / self.loop_frames
    w_fast = tau * f_fast / FAST_FRAMES
    ball_id = ids.i("ball")
    p = render_cut_grad(palette, ids)
    regolith_hi = mix(palette.chalk_mauve, palette.slate_1, 0.34)
    regolith_mid = mix(palette.chalk_dark, palette.ink, 0.42)
    inner = f'<clipPath id="{ball_id}"><circle r="{RADIUS}"/></clipPath><g clip-path="url(#{ball_id})">'
    inner += oval(0, 0, RADIUS + 3, RADIUS + 3, palette.ink)
    if solar_lighting:
      sa = radians(sun.angle)
      reach = 92.0 * sun.lateral
      cx_r = round(reach * cos(sa), 1)
      cy_r = round(reach * sin(sa), 1)
      lighting_origin = f'cx="{cx_r}" cy="{cy_r}"'
    else:
      lighting_origin = 'cx="70" cy="-90"'
    inner += (
        f'<radialGradient id="{ids.i("mreg")}" gradientUnits="userSpaceOnUse" {lighting_origin} r="256">'
        f'<stop offset="0" stop-color="{regolith_hi}" stop-opacity=".86"/>'
        f'<stop offset=".58" stop-color="{regolith_mid}" stop-opacity=".88"/>'
        f'<stop offset="1" stop-color="{palette.ink}"/>'
        "</radialGradient>"
        + oval(0, 0, RADIUS, RADIUS, ids.url("mreg"))
    )
    inner += _mercury_surface(w_slow, palette, "hero" if hero else "orrery", sun)
    if hero:
      glint = _q(0.62 + 0.16 * sin(w_fast))
      corona_op = _q(0.24 + 0.10 * cos(w_fast))
      rim_rot = f"{sun.angle:.2f}" if solar_lighting else "-24"
      inner += group(
          f"rotate({rim_rot})",
          f'<circle r="{RADIUS - 4}" fill="none" stroke="{palette.sun_core}" stroke-width="10" '
          f'stroke-dasharray="240 1200" stroke-dashoffset="-120" stroke-linecap="round" stroke-opacity="{corona_op:.3f}"/>'
          f'<circle r="{RADIUS - 2}" fill="none" stroke="{palette.sun_mid}" stroke-width="4.5" '
          f'stroke-dasharray="270 1200" stroke-dashoffset="-135" stroke-linecap="round" stroke-opacity="{glint:.3f}"/>',
      )
    inner += limb_shading_svg(RADIUS, palette, ids, "limb", max_op=0.68, centered=solar_lighting, sun=sun if solar_lighting else None)
    return p + inner + "</g>"

  def draw_frame(self, f_fast, f_slow, palette, anim=None):
    return orbit_frame(self, (), f_fast, f_slow, palette, anim, tail=_sodium_tail)

  def verify_extra(self, video_path: Path) -> None:
    from ..verify import check_orbit_video
    check_orbit_video(self, video_path)
