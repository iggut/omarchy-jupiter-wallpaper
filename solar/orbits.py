"""Shared moon trajectories and the individual wallpaper composition."""

from math import cos, sin, sqrt, tau
from typing import NamedTuple

from .backdrop import render_inner_astrolabe, render_outer_backdrop
from .base import FAST_FRAMES, RADIUS
from .lighting import moon_light, render_planet_lighting, shadow_ink
from .geometry import ROLL_DEG, SYSTEM_FRAMES, View, surface_frame
from .sky import dust_screen
from .svg import MEDALLION_CX, MEDALLION_CY, SvgIds, grad, group, render_medallion_frame, wind

SCALES = {"mercury": .78, "venus": .81, "earth": .80, "mars": .81, "jupiter": .70, "saturn": .51, "uranus": .617, "neptune": .73}

# Widths in the final 1920×1080 viewBox. Only silhouettes keep a fixed pen
# weight. Surface marks and the actual ring bands scale with the planet.
LIMB_WIDTH = 1.0
RING_WIDTH = .75


class Orbit(NamedTuple):
  turns: int
  radius: float
  height: float
  start: float
  roll: float = 0.
  # Periodic plane rotations in radians. Each harmonic gives cosine and
  # sine coefficients for sky angle and opening angle, respectively.
  precession: tuple[tuple[float, float, float, float], ...] = ()


# In portrait order. Radii increase as angular rates decrease. The crowded
# Jupiter and Saturn systems use fitted plane rotations to clear conjunctions
# without varying the orbit radius or changing the direction of travel.
TRACKS = {
    "earth": (Orbit(2, 322, 103, .45),),
    "mars": (Orbit(5, 267, 87, .86), Orbit(3, 346, 160, 4.)),
    "jupiter": (
      Orbit(18, 243, 175.441, 5.85167, 0.75995, (
          (-0.12748, 0.02535, -0.00532, -0.033),
          (0.0141, 0.03051, -0.02662, -0.0208),
          (0.02389, -0.0046, -0.14108, 0.01462),
          (0.077, -0.00674, -0.0518, 0.03174),
      )),
      Orbit(14, 289, 137.107, 3.95564, -0.85409, (
          (0.00765, 0.01791, -0.04263, -0.00738),
          (0.06481, 0.07283, -0.0721, -0.08454),
          (0.10919, -0.04253, -0.01619, -0.02312),
          (-0.01531, -0.09539, 0.0268, -0.19116),
      )),
      Orbit(6, 390, 215, 3.52, 0.0),
      Orbit(12, 309, 130, 0.42, 0.0),
      Orbit(9, 354, 272.835, 2.38145, -0.8114, (
          (-0.00514, -0.0228, -0.06196, 0.00071),
          (-0.00269, -0.00984, 0.00371, 0.04131),
          (-0.01761, 0.13056, 0.04128, -0.03085),
          (-0.02601, 0.01699, -0.01541, -0.01093),
      )),
      Orbit(11, 324, 196.29, 1.81715, -0.82019, (
          (-0.08881, -0.0978, 0.01756, -0.02087),
          (-0.01547, 0.14731, 0.0612, -0.13085),
          (0.24366, 0.05552, 0.0031, -0.11728),
          (-0.17726, 0.06122, -0.04333, -0.23437),
      )),
      Orbit(16, 257, 136.564, 3.10821, -0.44664, (
          (-0.05684, -0.07818, 0.15076, 0.09586),
          (-0.06214, 0.05639, -0.00475, -0.14154),
          (0.16512, 0.0981, -0.07412, -0.0091),
          (0.01158, -0.0728, -0.02789, -0.04158),
      )),
      Orbit(4, 413, 347.898, 1.64781, -0.72856, (
          (-0.01665, -0.12297, -0.0518, 0.07733),
          (0.01874, 0.0757, 0.10075, -0.04084),
          (-0.0425, 0.02558, 0.08431, -0.00796),
          (-0.00924, -0.0219, -0.07402, 0.0042),
      )),
      Orbit(8, 367, 261.132, 4.12176, 0.61369, (
          (-0.03032, -0.04858, -0.02892, -0.0817),
          (0.09174, -0.00187, 0.0854, -0.04109),
          (-0.07051, 0.0971, 0.13481, 0.03947),
          (-0.11106, 0.02348, -0.04092, 0.07566),
      )),
      Orbit(5, 401, 314.774, 1.58618, -0.35965, (
          (0.03918, 0.00815, -0.05849, 0.07557),
          (-0.05319, 0.10057, -0.05017, 0.00308),
          (0.00939, -0.01282, -0.00087, -0.00524),
          (0.00822, 0.02125, 0.01019, 0.00824),
      )),
      Orbit(7, 379, 329.916, 4.89243, 0.78705, (
          (0.14304, -0.04145, -0.12698, 0.00507),
          (0.14177, 0.07071, 0.04425, -0.11274),
          (0.03031, 0.04543, 0.14451, 0.06158),
          (-0.02267, 0.02004, -0.01521, 0.12484),
      )),
      Orbit(10, 340, 188.302, 1.52806, 0.69324, (
          (0.03761, -0.02007, 0.00876, -0.0468),
          (-0.00658, -0.00844, 0.10373, -0.05773),
          (0.0848, 0.02156, 0.0754, 0.11852),
          (-0.13085, -0.01418, 0.21865, 0.16237),
      )),
      Orbit(15, 272, 150.135, 2.45618, 0.49396, (
          (-0.09983, -0.18336, -0.08295, 0.02696),
          (-0.0758, -0.03561, -0.02111, -0.06456),
          (0.19062, -0.12478, -0.05702, -0.03764),
          (0.04298, -0.07161, -0.01551, -0.06597),
      )),
    ),
    "saturn": (
      Orbit(6, 530, 224, 2.23, 0.0),
      Orbit(7, 512, 329.751, 3.7218, -0.79109, (
          (0.0652, 0.00641, 0.02596, 0.00323),
          (0.06359, -0.05486, 0.10596, 0.08045),
      )),
      Orbit(5, 545, 338.233, 2.11042, 0.59142, (
          (0.06873, -0.00536, 0.0191, 0.08372),
          (0.09694, -0.00555, 0.0507, -0.04967),
      )),
      Orbit(4, 558, 502.184, 3.06512, 0.18038, (
          (0.05007, -0.03006, -0.01496, 0.04047),
          (0.06701, -0.02096, 0.01974, -0.03828),
      )),
      Orbit(8, 494, 245.631, 3.12403, -0.70473, (
          (0.0234, 0.01593, 0.09569, 0.06692),
          (-0.03398, -0.03207, 0.03451, -0.01526),
      )),
      Orbit(10, 458, 322.331, 0.45038, 0.83985, (
          (-0.01314, -0.12888, 0.03173, -0.07099),
          (-0.00873, -0.09804, 0.00664, -0.09516),
      )),
      Orbit(9, 476, 301.79, 5.18569, -0.34814, (
          (-0.01616, 0.04706, -0.05414, 0.10553),
          (-0.02431, 0.07286, 0.05375, -0.07148),
      )),
      Orbit(12, 438, 232.037, 1.88471, 0.46703, (
          (0.03679, -0.03445, 0.07363, -0.04278),
          (0.09373, -0.03654, -0.01994, -0.04236),
      )),
      Orbit(14, 421, 264.729, 5.5517, 0.71396, (
          (-0.01237, -0.02948, 0.04863, -0.06732),
          (-0.04027, -0.03243, -0.0415, -0.08175),
      )),
    ),
    "uranus": (
      Orbit(-3, 445, 416.705, 5.12096, 1.86469),
      Orbit(-4, 429, 348.783, 2.41633, 0.97241),
      Orbit(-5, 413, 327.109, 3.08179, 1.89075),
      Orbit(-6, 397, 253.732, 4.72494, 1.84332),
      Orbit(-7, 381, 218.191, 6.14919, 0.97119),
      Orbit(-8, 365, 179.694, 4.7514, 1.89074),
      Orbit(-9, 349, 235.215, 1.49719, 1.27858),
    ),
    "neptune": (
      Orbit(3, 371, 345.631, 3.10628, -0.11688),
      Orbit(4, 340, 219.305, 1.70186, -0.08354),
      Orbit(5, 308, 195.8, 4.3618, 0.17555),
      Orbit(6, 278, 149.676, 4.88511, -0.1613),
      Orbit(7, 246, 145.802, 1.67354, -0.32959),
    ),
}


def orbital_phase(planet, frame):
  """Use the moon period in either composition."""
  return tau * (frame % planet.moon_frames) / planet.moon_frames if planet.moon_frames else 0.


def positions(planet, phase):
  """Project each orbit into the local frame used for lighting and depth."""
  points = []
  for orbit in TRACKS[planet.slug]:
    angle = orbit.start + orbit.turns*phase
    roll = orbit.roll
    height = orbit.height
    depth = sqrt(orbit.radius**2 - height**2)
    if orbit.precession:
      tilt = 0.
      for k, (rc, tc, rs, ts) in enumerate(orbit.precession, 1):
        c, s = cos(k*phase), sin(k*phase)
        roll += rc*c + rs*s
        tilt += tc*c + ts*s
      height, depth = (height*cos(tilt) + depth*sin(tilt),
                       depth*cos(tilt) - height*sin(tilt))
    u, v = orbit.radius*cos(angle), height*sin(angle)
    points.append((u*cos(roll) - v*sin(roll), u*sin(roll) + v*cos(roll), depth*sin(angle)))
  return points


def render_globe(planet, fast, frame, palette, sun, shadows, *, screen_scale, detail="hero", anim=None, id_prefix=""):
  """Draw local art, compensating for placement, perspective and camera zoom."""
  w_fast = tau * (fast % FAST_FRAMES) / FAST_FRAMES
  ry = RADIUS * getattr(planet, "oblate", 1.0)
  lit_ids = SvgIds(f"{id_prefix}lit_")
  options = {"sun": sun}
  if planet.slug == "mercury":
    options["solar_lighting"] = True
  if planet.slug in ("jupiter", "neptune"):
    options["orbit_phase"] = tau * (frame % SYSTEM_FRAMES) / SYSTEM_FRAMES
  # Ringed planets place the limb outline between the globe and foreground rings.
  if planet.slug in ("jupiter", "saturn", "uranus", "neptune"):
    options["screen_scale"] = screen_scale
  if planet.slug in ("saturn", "uranus"):
    options["moon_shadows"] = shadows
    options["fast_phase"] = w_fast
    light = ""
  elif planet.slug in ("jupiter", "neptune"):
    options["illumination"] = render_planet_lighting(
        sun, palette, lit_ids, slug=planet.slug, ry=ry, detail=detail,
        cast_shadows=shadows, fast_phase=w_fast, screen_scale=screen_scale,
    )
    light = ""
  else:
    emissive = planet.render_emissive(
        fast, surface_frame(planet, frame), palette,
        detail=detail, id_prefix=id_prefix, sun=sun,
    )
    light = (
        render_planet_lighting(
            sun, palette, lit_ids, slug=planet.slug, ry=ry, detail=detail,
            cast_shadows=shadows, fast_phase=w_fast, screen_scale=screen_scale,
        )
        + emissive
        + limb_outline(palette, screen_scale, ry)
    )
  body = planet.render_body(fast, surface_frame(planet, frame), palette,
                            detail=detail, id_prefix=id_prefix, anim=anim, **options)
  return body + light


def limb_outline(palette, screen_scale, ry=RADIUS):
  return (f'<ellipse rx="{RADIUS}" ry="{ry}" fill="none" stroke="{palette.ink}" '
          f'stroke-width="{LIMB_WIDTH / screen_scale:.6f}" stroke-opacity=".78"/>')


def _intro_dust(anim, palette):
  """Two bristles catch the light behind the limb and dissolve into the sky."""
  if anim is None or anim["sky"] >= 1:
    return ""
  t = anim["stroke"]
  wash = grad("intro_wash", palette.sky_start, palette.sky_end,
              'gradientUnits="userSpaceOnUse" x1="-265" y1="70" x2="265" y2="-70"')
  ids = SvgIds("intro_")
  grain = dict(screen=ids.url("dust_screen"), light=palette.cut_highlight)
  trail = (
      wind([(-291, 33, 0), (-240, -16, 21), (-115, -51, 47), (57, -40, 64),
            (206, -79, 29), (276, -61, 0)], "url(#intro_wash)", .85, 2, reveal=t, **grain)
      + wind([(283, -50, 0), (218, 8, 16), (133, 36, 51), (-35, 61, 68),
              (-223, 40, 32), (-272, 83, 0)], "url(#intro_wash)", .71, 4, reveal=t, **grain)
      + wind([(-268, 68, 0), (-209, 97, 6), (-87, 78, 15), (132, 7, 0)],
             palette.cut_highlight, .64, 5, reveal=t)
  )
  return (wash + dust_screen(palette, ids) + f'<g opacity="{1 - anim["sky"]:.5f}" '
          f'transform="translate({MEDALLION_CX} {MEDALLION_CY}) rotate({ROLL_DEG})">{trail}</g>')


def orbit_frame(planet, poses, fast, slow, palette, anim, *, backdrop="", tail=None):
  # Once the camera is parked, use the native loop drawing path for the
  # remaining moving frames. There is no final-frame change of filters or clips.
  if anim is not None and anim["camera"] == 0:
    anim = None
  view = View.at_frame(planet, slow)
  sun = view.sun()
  screen_sun_deg = sun.angle + planet.axial_tilt_deg
  bg_ids = SvgIds("bg_")
  outer_bg = render_outer_backdrop(planet, palette, anim=anim, ids=bg_ids, frame=slow)
  inner_bg = render_inner_astrolabe(planet, palette, screen_sun_deg, fast, anim=anim, ids=bg_ids)
  disc = None if anim is None else anim["disc"]
  scale = SCALES[planet.slug]
  oblate = getattr(planet, "oblate", 1.0)
  sh_col = shadow_ink(palette)
  shadows = ""
  layers = []
  w = tau * fast / FAST_FRAMES
  points = positions(planet, orbital_phase(planet, slow)) if poses else ()
  for i, (pose, (x, y, z)) in enumerate(zip(poses, points, strict=True)):
    reveal = 1 if anim is None else anim["sprites"][i]
    if reveal <= 0:
      continue
    px, py, size, _, (u, v, h, j) = pose[:5]
    # Cancel the old portrait's bob so the eclipse and artwork use one centre.
    px += u*(1-cos(w)) + v*sin(w)
    py += h*(1-cos(w)) + j*sin(w)
    m_r = size / scale
    shadow, coverage = sun.eclipse(
        x, y, z, m_r, sh_col, ids=SvgIds(f"msh{i}_"), oblate=oblate, detail="hero",
    )
    shadows += shadow if reveal == 1 else f'<g opacity="{reveal:.5f}">{shadow}</g>'
    _, u_m, v_m = sun.moon_eclipse_info(x, y, z, m_r)
    sprites = [0.] * len(poses)
    sprites[i] = 1.
    face = moon_light(
        view.sun(points[i]),
        coverage,
        palette,
        ids=SvgIds(f"ml{i}_"),
        eclipse_info=(u_m, v_m, m_r),
        blood_moon=(planet.slug == "earth"),
        screen_radius=size * (disc or 1.),
        detail="hero",
    )
    if planet.slug == "earth":
      portrait = planet.render_companions(fast, palette, anim={"sprites": sprites}, illumination=face)
    elif planet.slug in ("jupiter", "saturn", "neptune"):
      portrait = planet.render_companions(
          fast, palette, anim={"sprites": sprites},
          moon_lights=[face]*len(poses), moon_coverages=[coverage]*len(poses),
      )
    else:
      portrait = planet.render_companions(fast, palette, anim={"sprites": sprites}, moon_lights=[face]*len(poses))
    transform = f"translate({x:.4f} {y:.4f}) scale({1/scale:.6f}) translate({-px:.5f} {-py:.5f})"
    if reveal < 1:
      portrait = f'<g opacity="{reveal:.5f}">{portrait}</g>'
    layers.append((z, group(transform, portrait)))

  if tail is not None:
    # Align the hand-drawn tail's 16-degree slope with the antisolar ray.
    transform = f"rotate({sun.angle-16:.5f}) translate(-167 0) scale(.82) translate(-876 -620)"
    backdrop = group(transform, tail(w, fast, palette, SvgIds()))
  body = render_globe(planet, fast, slow, palette, sun, shadows,
                      screen_scale=scale * (disc or 1.), detail="hero")
  layers.append((0, backdrop + body))
  content = "".join(node for _, node in sorted(layers, key=lambda layer: layer[0]))
  placement = f"translate({MEDALLION_CX} {MEDALLION_CY}) rotate({planet.axial_tilt_deg:g}) scale({scale})"
  stars = planet.render_stars(fast, palette, anim=anim)
  return render_medallion_frame(
      palette,
      "",
      "",
      "",
      disc_scale=disc,
      intro=anim,
      medallion_content_svg=_intro_dust(anim, palette) + stars + group(placement, content),
      outer_bg_svg=outer_bg,
      inner_bg_svg=inner_bg,
  )
