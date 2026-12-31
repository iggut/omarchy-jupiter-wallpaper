"""Shared hand-drawn surface projection, limb lighting, and Totoro-eye companions."""

from __future__ import annotations

from math import atan2, copysign, cos, hypot, pi, radians, sin, sqrt, tau

from .base import RADIUS
from .svg import SvgIds, contour, group, oval, path, pts_d, strokes, weather
from .theme import ThemePalette, mix


class SurfaceMap:
  """Paint features in a face-on reference view, then rotate over a sphere.

  Generalized from Jupiter's ``MoonMap`` so both moons (``radius=24``) and
  full-scale rocky planets (``radius=222``) share the exact same tapered-stroke,
  foreshortened-pit, and weathering grammar.
  """

  def __init__(
      self,
      rot: float,
      texture: float = 1.0,
      *,
      radius: float = 24.0,
      ink: str = "#181826",
      ejecta_core: str = "#fff5e9",
  ) -> None:
    self.texture = texture
    self.radius = radius
    self.r2 = radius * radius
    self.ink_color = ink
    self.ejecta_core = ejecta_core
    self.cs, self.sn = cos(radians(rot)), sin(radians(rot))
    self.ink: list[str] = []

  def paint(self, pts, color: str, opacity: float = 1.0) -> None:
    projected = []
    for x, y in pts:
      x, y = weather(x, y, self.texture)
      z = sqrt(max(0.0, self.r2 - x * x - y * y))
      if z > 0:
        if z * self.cs >= x * self.sn:
          x = x * self.cs + z * self.sn
        else:
          x = copysign(hypot(x, z), x)
      projected.append((x, y))
    self.ink.append(path(pts_d(projected), color, opacity))

  def patch(self, knots, color: str, opacity: float = 1.0) -> None:
    bank = []
    for (x, y), (u, v) in zip(knots, knots[1:] + knots[:1]):
      bank.extend([(0.8 * x + 0.2 * u, 0.8 * y + 0.2 * v), (0.2 * x + 0.8 * u, 0.2 * y + 0.8 * v)])
    self.paint(contour(bank, True, 4), color, opacity)

  def line(self, knots, width: float, color: str, opacity: float = 1.0, offset: float = 0.0) -> None:
    self.trace(contour(knots), width, color, opacity, offset)

  def trace(self, pts, width: float, color: str, opacity: float = 1.0, offset: float = 0.0) -> None:
    left, right = [], []
    n = len(pts) - 1
    for j, (x, y) in enumerate(pts):
      a, b = pts[max(0, j - 1)], pts[min(j + 1, n)]
      dx, dy = b[0] - a[0], b[1] - a[1]
      size = hypot(dx, dy) or 1.0
      t = j / max(1, n)
      h = 0.5 * width * sin(pi * t) ** 0.46 * (1 + 0.21 * sin(13 * t + x * 0.3) + 0.11 * cos(23 * t + y))
      for bank, dist in ((left, offset + h), (right, offset - h)):
        bank.append((x - dist * dy / size, y + dist * dx / size))
    self.paint(left + right[::-1], color, opacity)

  def dab(
      self,
      x: float,
      y: float,
      r: float,
      color: str,
      opacity: float = 1.0,
      aspect: float = 1.0,
      rough: float = 0.12,
  ) -> None:
    a = atan2(y, x)
    foreshorten = sqrt(max(0.1, 1.0 - (x * x + y * y) / self.r2))
    pts = []
    for k in range(32):
      t = tau * k / 32
      v = r * (1 + rough * (sin(3 * t + y) + 0.57 * cos(5 * t - x) + 0.31 * sin(8 * t + x)))
      u, v = v * cos(t) * foreshorten, v * sin(t) * aspect
      pts.append((x + u * cos(a) - v * sin(a), y + u * sin(a) + v * cos(a)))
    self.paint(pts, color, opacity)

  def pit(self, x: float, y: float, r: float, tint: str) -> None:
    scale = self.radius / 24.0
    self.dab(x, y, r, tint, 0.88, rough=0.067)
    if r > 0.83 * scale:
      self.dab(x + 0.11 * r, y - 0.13 * r, 0.73 * r, self.ink_color, 0.96, rough=0.086)
    if r > 1.95 * scale:
      self.dab(x, y, 0.2 * r, tint, 0.87)

  def ejecta(self, x: float, y: float, r: float, color: str, rays) -> None:
    scale = self.radius / 24.0
    for j, (dx, dy) in enumerate(rays):
      self.line(
          [(x, y), (x + dx * 0.4 + 0.18 * scale * sin(j), y + dy * 0.42), (x + dx, y + dy)],
          (0.46 + 0.21 * (j % 3)) * scale,
          color,
          0.8,
      )
    self.dab(x, y, r, color, 0.96, rough=0.17)
    self.dab(x + 0.15 * scale, y - 0.15 * scale, 0.46 * r, self.ejecta_core)


def limb_shading_svg(radius: float, palette: ThemePalette, ids: SvgIds, name: str = "limb", max_op: float = 0.67,
                     *, centered: bool = False, sun=None) -> str:
  """Standard evening-limb falloff subtly oriented toward live sunlight."""
  d = palette.ink
  if centered:
    fx = fy = 0
  elif sun is not None:
    ang = radians(sun.angle)
    reach = radius * 0.38 * sun.lateral
    fx = round(reach * cos(ang))
    fy = round(reach * sin(ang))
  else:
    fx = round(radius * 84 / 222)
    fy = round(-radius * 90 / 222)
  return (
      f'<radialGradient id="{ids.i(name)}" gradientUnits="userSpaceOnUse" '
      f'cx="0" cy="0" fx="{fx}" fy="{fy}" r="{radius}">'
      f'<stop offset=".34" stop-color="{d}" stop-opacity="0"/>'
      f'<stop offset=".82" stop-color="{d}" stop-opacity=".10"/>'
      f'<stop offset="1" stop-color="{d}" stop-opacity="{max_op:.2f}"/>'
      "</radialGradient>"
      + oval(0, 0, radius, radius, ids.url(name))
  )


def render_eye_pair(
    palette: ThemePalette,
    ids: SvgIds,
    eye_id_base: str,
    *,
    frame: float,
    blink_frame: float,
    angle_deg: float,
    tilt_deg: float,
    rx_base: float,
    ry_base: float,
    asym_r: float,
    asym_y: float,
    iris_color: str,
    iris_opacity: float,
    gaze_x: float,
    gaze_y: float,
    is_minor: bool,
    catchlight_r: float,
) -> str:
  """Render the signature Totoro-style shaded sclera eye pair with smooth cosine blinks."""
  d = palette.ink
  df = frame - blink_frame
  if -4 < df < 0:
    blink = 0.5 * (1 - cos(pi * (df + 4) / 4))
  elif 0 <= df <= 1:
    blink = 1.0
  elif 1 < df < 7:
    blink = 0.5 * (1 + cos(pi * (df - 1) / 6))
  else:
    blink = 0.0

  la = radians(-(angle_deg + tilt_deg))
  cx1 = 0.85 * cos(la) + 0.85 * sin(la)
  cy1 = 0.85 * sin(la) - 0.85 * cos(la)
  halos = ""
  eyes = ""
  for k, sign in enumerate((-1, 1)):
    X = sign * (6.32 if is_minor else 6.05)
    Y = -0.8 + (asym_y if sign > 0 else -asym_y)
    erx = rx_base + (asym_r if sign > 0 else -asym_r)
    ery = ry_base + (asym_r * 0.8 if sign > 0 else -asym_r * 0.8)
    halos += oval(f"{X:.2f}", f"{Y:.2f}", f"{erx + 1.35:.2f}", f"{ery + 1.35:.2f}", d)
    if blink >= 0.88:
      eyes += strokes(
          f"M{X - erx * 0.65:.2f} {Y + 1.2:.2f} Q{X:.2f} {Y + 2.3:.2f} {X + erx * 0.65:.2f} {Y + 1.2:.2f}",
          palette.eye_blink,
          0.60,
          0.42,
      )
    else:
      cid = ids.i(f"{eye_id_base}_{k}")
      eyes += f'<clipPath id="{cid}"><ellipse cx="{X:.2f}" cy="{Y:.2f}" rx="{erx:.2f}" ry="{ery:.2f}"/></clipPath>'
      inner = group(
          f"translate({X:.2f} {Y:.2f}) rotate({-(angle_deg + tilt_deg)}) translate({-X:.2f} {-Y:.2f})",
          oval(f"{X:.2f}", f"{Y:.2f}", f"{erx + 0.2:.2f}", f"{ery + 0.2:.2f}", ids.url("eye_gal")),
      )
      inner += oval(f"{X:.2f}", f"{Y - ery * 0.82:.2f}", f"{erx * 1.15:.2f}", f"{ery * 0.42:.2f}", d, 0.14)
      px, py, pr = X - sign * 0.45 + gaze_x, Y + gaze_y, 2.75 if is_minor else 2.45
      inner += oval(f"{px - 0.12:.2f}", f"{py + 0.12:.2f}", f"{pr + 0.55:.2f}", f"{pr + 0.55:.2f}", iris_color, iris_opacity)
      inner += oval(f"{px:.2f}", f"{py:.2f}", f"{pr:.2f}", f"{pr * 1.04:.2f}", d)
      inner += oval(f"{px + cx1:.2f}", f"{py + cy1:.2f}", f"{catchlight_r:.2f}", f"{catchlight_r:.2f}", palette.catchlight, 0.94)
      inner += oval(f"{px - cx1 * 0.65:.2f}", f"{py - cy1 * 0.65:.2f}", "0.36", "0.36", palette.catchlight_soft, 0.55)
      if blink > 0.005:
        lid_y = (Y - ery - 1.5) + blink * (2 * ery + 2.2)
        inner += path(
            f"M{X - erx - 2:.2f} {Y - ery - 4:.2f} H{X + erx + 2:.2f} V{lid_y:.2f} "
            f"Q{X:.2f} {lid_y + 1.3 * (1 - 0.5 * blink):.2f} {X - erx - 2:.2f} {lid_y:.2f} Z",
            d,
        )
        if blink > 0.3:
          bot_y = (Y + ery + 1.5) - blink * (0.35 * ery + 1.2)
          inner += path(
              f"M{X - erx - 2:.2f} {Y + ery + 4:.2f} H{X + erx + 2:.2f} V{bot_y:.2f} "
              f"Q{X:.2f} {bot_y - 0.9:.2f} {X - erx - 2:.2f} {bot_y:.2f} Z",
              d,
          )
      eyes += f'<g clip-path="url(#{cid})">{inner}</g>'
  return group(f"rotate({tilt_deg} 0 -0.8)", halos + eyes)


def moon_ground(
    contour_d: str, gradient_id: str, palette: ThemePalette, tint: str, strength: float = .40,
) -> str:
  """Keep some midtone under the terrain so dark dots show on the ink base.

  A gradient fitted to the silhouette darkens towards the limb, including
  irregular rocks. The directional light and eclipse go over the finished face.
  """
  ink = palette.ink
  return (
      f'<radialGradient id="{gradient_id}" r=".5">'
      f'<stop offset="0" stop-color="{mix(ink, tint, strength)}"/>'
      f'<stop offset=".6" stop-color="{mix(ink, tint, .83*strength)}"/>'
      f'<stop offset=".88" stop-color="{mix(ink, tint, .48*strength)}"/>'
      f'<stop offset="1" stop-color="{ink}"/></radialGradient>'
      + path(contour_d, f"url(#{gradient_id})")
  )


def moon_terrain(
    contour_d: str, terrain: str, idx: int, angle: float,
    palette: ThemePalette, ids: SvgIds, *, illuminated: bool,
) -> str:
  """Clip the map and its ink edge, leaving the clip available for shadows over the eyes."""
  clip_id = ids.i(f"m{idx}")
  rim = ""
  if illuminated:
    # Carry the contour across bright terrain without expanding the silhouette.
    finish = strokes(contour_d, palette.ink, 1.35, .76)
  else:
    # Standalone sprites without orbital illumination use the fixed studio light.
    rim_id = ids.i(f"rim{idx}")
    rim = (
        f'<linearGradient id="{rim_id}" gradientUnits="userSpaceOnUse" '
        f'x1="-17" y1="17" x2="17" y2="-17" gradientTransform="rotate({-angle})">'
        f'<stop offset="0" stop-color="{palette.rim_light}" stop-opacity="0"/>'
        f'<stop offset=".55" stop-color="{palette.rim_light}" stop-opacity="0"/>'
        f'<stop offset="1" stop-color="{palette.rim_light}" stop-opacity=".9"/>'
        "</linearGradient>"
    )
    finish = (
        group(f"rotate({-angle})", f'<rect x="-26" y="-26" width="52" height="52" fill="{ids.url("shade")}"/>')
        + strokes(contour_d, f"url(#{rim_id})", 2.4)
    )
  return (
      rim + f'<clipPath id="{clip_id}"><path d="{contour_d}"/></clipPath>'
      f'<g clip-path="url(#{clip_id})">{terrain}{finish}</g>'
  )


def render_minor_stone(
    idx: int,
    x: float,
    y: float,
    r: float,
    a: float,
    orbit_vec: tuple[float, float, float, float],
    w: float,
    f: float,
    palette: ThemePalette,
    ids: SvgIds,
    *,
    contour_d: str,
    tint: str,
    blink_frame: float,
    rx_base: float,
    ry_base: float,
    tilt_deg: float,
    gaze_x: float,
    gaze_y: float,
    ground_strength: float = .40,
    terrain_fn=None,
    plume_svg: str = "",
    illumination: str = "",
    sc: float = 1.0,
    is_minor: bool = True,
    iris_op: float | None = None,
    catchlight_r: float | None = None,
    eye_id_prefix: str = "e",
) -> str:
  """Render a floating moon/companion with lighting, terrain, plume, and Totoro eyes."""
  if sc <= 0:
    return ""
  u, v, h, j = orbit_vec
  x += u * (1 - cos(w)) + v * sin(w)
  y += h * (1 - cos(w)) + j * sin(w)
  phase = w + idx * 1.8
  if is_minor:
    a += 4.8 * sin(phase) + 1.45 * sin(2 * w - idx)
    rot = 10 * sin(phase - 0.6) + 2 * sin(2 * w + idx)
  else:
    rot = 6 * sin(w + idx)

  s = moon_ground(contour_d, ids.i(f"ground{idx}"), palette, tint, ground_strength)
  terrain = terrain_fn(rot) if terrain_fn else ""
  clip_id = ids.i(f"m{idx}")
  s += moon_terrain(contour_d, terrain, idx, a, palette, ids, illuminated=bool(illumination))

  if plume_svg:
    s = plume_svg + s

  if is_minor:
    asym_r, asym_y = 0.27 * cos(idx), 0.37 * sin(idx)
    glance = ((1 + cos(w + 2.37 * idx)) / 2) ** 10
    gx = gaze_x + 0.44 * sin(phase) + (1.9 if gaze_x < 0 else -1.9) * glance
    gy = gaze_y + 0.33 * cos(2 * w + idx) - 1.2 * glance
    iop = 0.35 if iris_op is None else iris_op
    cr = 1.05 if catchlight_r is None else catchlight_r
  else:
    asym_r, asym_y = 0.18 * cos(idx), 0.20 * sin(idx)
    gx = (1.35 if x < 960 else -1.35) + 0.55 * sin(w + idx * 1.7)
    gy = 0.75 + 0.30 * cos(2 * w + idx)
    iop = 0.45 if iris_op is None else iris_op
    cr = 0.90 if catchlight_r is None else catchlight_r

  s += render_eye_pair(
      palette,
      ids,
      f"{eye_id_prefix}{idx}",
      frame=f,
      blink_frame=blink_frame,
      angle_deg=a,
      tilt_deg=tilt_deg,
      rx_base=rx_base,
      ry_base=ry_base,
      asym_r=asym_r,
      asym_y=asym_y,
      iris_color=tint,
      iris_opacity=iop,
      gaze_x=gx,
      gaze_y=gy,
      is_minor=is_minor,
      catchlight_r=cr,
  )
  if illumination:
    s += f'<g clip-path="url(#{clip_id})">{group(f"rotate({-a})", illumination)}</g>'
  sc_s = r / 24 if sc == 1 else f"{r / 24 * sc:.4f}"
  return group(f"translate({x} {y}) rotate({a}) scale({sc_s})", s)


class SphereSurface:
  """Continuous 360-degree 3D unit-sphere projector for rotating rocky worlds.

  Smooths paths in 3D Cartesian space (eliminating antimeridian and polar
  singularities) and performs exact horizon clipping against ``z >= 0`` so
  continents, polar caps, canyons, basins, and craters wrap seamlessly behind
  the limb with zero chords, bowties, or popping.
  """

  # Upper-right directional sunlight in screen coordinates (matches Jupiter fx=84, fy=-90)
  _SUN_SX = 0.682
  _SUN_SY = -0.731

  def __init__(
      self,
      lon_offset_rad: float,
      *,
      radius: float = 222.0,
      ink: str = "#181826",
      ejecta_core: str = "#fff5e9",
      axial_pitch_deg: float = 0.0,
      sun_dir: tuple[float, float] | None = None,
  ) -> None:
    self.lon_offset = lon_offset_rad
    self.cl, self.sl = cos(lon_offset_rad), sin(lon_offset_rad)
    self.radius = radius
    self.ink_color = ink
    self.ejecta_core = ejecta_core
    pitch = radians(axial_pitch_deg)
    self.cp, self.sp = cos(pitch), sin(pitch)
    if sun_dir is not None:
      mag = hypot(sun_dir[0], sun_dir[1]) or 1.0
      self.sun_sx, self.sun_sy = sun_dir[0] / mag, sun_dir[1] / mag
    else:
      self.sun_sx, self.sun_sy = self._SUN_SX, self._SUN_SY
    self.ink: list[str] = []

  @staticmethod
  def _ll_to_vec(lon_deg: float, lat_deg: float) -> tuple[float, float, float]:
    lo = radians(lon_deg)
    la = radians(lat_deg)
    clat, slat = cos(la), sin(la)
    return clat * sin(lo), slat, clat * cos(lo)

  @staticmethod
  def _norm(v: tuple[float, float, float]) -> tuple[float, float, float]:
    m = sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
    return v[0] / m, v[1] / m, v[2] / m

  def _rot_vec(self, vx: float, vy: float, vz: float) -> tuple[float, float, float]:
    rx = vx * self.cl + vz * self.sl
    rz0 = -vx * self.sl + vz * self.cl
    y = -(vy * self.cp - rz0 * self.sp)
    z = vy * self.sp + rz0 * self.cp
    return rx, y, z

  def _screen_from_vec(self, x: float, y: float, z: float) -> tuple[float, float, float]:
    if z < 0.0:
      mag = hypot(x, y) or 1.0
      scale = (1.0 + min(0.06, -z * 0.22)) / mag
      return x * self.radius * scale, y * self.radius * scale, z
    return x * self.radius, y * self.radius, z

  def project(self, lon_deg: float, lat_deg: float) -> tuple[float, float, float]:
    vx, vy, vz = self._ll_to_vec(lon_deg, lat_deg)
    rx, ry, rz = self._rot_vec(vx, vy, vz)
    return self._screen_from_vec(rx, ry, rz)

  def _tangent_basis(self, lon_deg: float, lat_deg: float):
    lo, la = radians(lon_deg), radians(lat_deg)
    cl, sl = cos(lo), sin(lo)
    ca, sa = cos(la), sin(la)
    center = (ca * sl, sa, ca * cl)
    east = (cl, 0.0, -sl)
    north = (-sa * sl, ca, -sa * cl)
    return center, east, north

  def _cap_vec(
      self,
      center: tuple[float, float, float],
      east: tuple[float, float, float],
      north: tuple[float, float, float],
      ang_rad: float,
      t: float,
      rough_v: float = 1.0,
  ) -> tuple[float, float, float]:
    rr = ang_rad * rough_v
    sr, cr = sin(rr), cos(rr)
    ct, st = cos(t), sin(t)
    tx = east[0] * ct + north[0] * st
    ty = east[1] * ct + north[1] * st
    tz = east[2] * ct + north[2] * st
    return self._norm((
        center[0] * cr + tx * sr,
        center[1] * cr + ty * sr,
        center[2] * cr + tz * sr,
    ))

  def _smooth_3d(self, lonlat_knots, closed: bool, steps: int = 5) -> list[tuple[float, float, float]]:
    vecs = [self._ll_to_vec(lo, la) for lo, la in lonlat_knots]
    if len(vecs) < 2:
      return [self._rot_vec(*v) for v in vecs]
    smoothed = contour(vecs, closed, steps)
    return [self._rot_vec(*self._norm(v)) for v in smoothed]

  @staticmethod
  def _horizon_intersect(
      a: tuple[float, float, float],
      b: tuple[float, float, float],
  ) -> tuple[float, float, float]:
    dz = b[2] - a[2]
    t = 0.0 if abs(dz) < 1e-12 else (-a[2] / dz)
    t = max(0.0, min(1.0, t))
    ix = a[0] + t * (b[0] - a[0])
    iy = a[1] + t * (b[1] - a[1])
    m = hypot(ix, iy) or 1.0
    return ix / m, iy / m, 0.0

  def _horizon_arc_pts(
      self,
      h_out: tuple[float, float, float],
      h_in: tuple[float, float, float],
      back_verts: list[tuple[float, float, float]],
      r_pad: float,
  ) -> list[tuple[float, float]]:
    a0 = atan2(h_out[1], h_out[0])
    a1 = atan2(h_in[1], h_in[0])
    # Follow exact azimuth winding of discarded back-hemisphere vertices
    samples = [h_out] + [v for v in back_verts if hypot(v[0], v[1]) > 0.02] + [h_in]
    delta = 0.0
    prev_a = atan2(samples[0][1], samples[0][0])
    for v in samples[1:]:
      cur_a = atan2(v[1], v[0])
      step = ((cur_a - prev_a + pi) % tau) - pi
      delta += step
      prev_a = cur_a
    # Fallback to shorter arc if back vertices crossed right over the rear pole
    if abs(delta) < 1e-4:
      delta = ((a1 - a0 + pi) % tau) - pi
    n_steps = max(2, int(abs(delta) / radians(5.0)) + 1)
    pts = []
    for k in range(n_steps + 1):
      ang = a0 + delta * (k / n_steps)
      pts.append((r_pad * cos(ang), r_pad * sin(ang)))
    return pts

  def _clip_closed_front(
      self,
      ring: list[tuple[float, float, float]],
      r_pad_mult: float = 1.03,
  ) -> list[tuple[float, float]]:
    n = len(ring)
    if n < 3:
      return []
    has_front = any(v[2] >= 0.0 for v in ring)
    if not has_front:
      return []
    if all(v[2] >= 0.0 for v in ring):
      return [(v[0] * self.radius, v[1] * self.radius) for v in ring]

    # Rotate starting index to a front vertex so runs partition cleanly
    start = next(i for i, v in enumerate(ring) if v[2] >= 0.0)
    ordered = ring[start:] + ring[:start]
    r_pad = self.radius * r_pad_mult
    out: list[tuple[float, float]] = []
    i = 0
    while i < n:
      v = ordered[i]
      if v[2] >= 0.0:
        out.append((v[0] * self.radius, v[1] * self.radius))
        i += 1
        continue
      # Entering back hemisphere from ordered[i - 1]
      prev_v = ordered[i - 1]
      h_out = self._horizon_intersect(prev_v, v)
      back_verts = [v]
      i += 1
      while i < n and ordered[i][2] < 0.0:
        back_verts.append(ordered[i])
        i += 1
      next_v = ordered[i % n]
      h_in = self._horizon_intersect(back_verts[-1], next_v)
      out.extend(self._horizon_arc_pts(h_out, h_in, back_verts, r_pad))
    return out

  def _clip_open_front(
      self,
      chain: list[tuple[float, float, float]],
  ) -> list[list[tuple[float, float, float]]]:
    segs: list[list[tuple[float, float, float]]] = []
    cur: list[tuple[float, float, float]] = []
    for i, v in enumerate(chain):
      if v[2] >= 0.0:
        if not cur and i > 0 and chain[i - 1][2] < 0.0:
          cur.append(self._horizon_intersect(chain[i - 1], v))
        cur.append(v)
      else:
        if cur:
          cur.append(self._horizon_intersect(chain[i - 1], v))
          if len(cur) >= 2:
            segs.append(cur)
          cur = []
    if len(cur) >= 2:
      segs.append(cur)
    return segs

  def _emit_ring_patch(self, ring: list[tuple[float, float, float]], color: str, opacity: float) -> None:
    if len(ring) < 3:
      return
    max_z = max(v[2] for v in ring)
    if max_z < 0.005:
      return
    xy = self._clip_closed_front(ring)
    if len(xy) < 3:
      return
    self.ink.append(path(pts_d(xy), color, opacity))

  def _emit_chain_ribbon(
      self,
      chain: list[tuple[float, float, float]],
      width_px: float,
      color: str,
      opacity: float,
      taper_pow: float = 0.45,
      seed: float = 0.0,
  ) -> None:
    for seg in self._clip_open_front(chain):
      xy = [(v[0] * self.radius, v[1] * self.radius) for v in seg]
      n = len(xy) - 1
      if n < 1:
        continue
      left, right = [], []
      for j, (x, y) in enumerate(xy):
        a, b = xy[max(0, j - 1)], xy[min(j + 1, n)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        sz = hypot(dx, dy) or 1.0
        t = j / n
        z = seg[j][2]
        z_fade = max(0.0, min(1.0, z * 2.8 + 0.18))
        h = 0.5 * width_px * (sin(pi * t) ** taper_pow) * (0.28 + 0.72 * z_fade) * (
            1.0 + 0.19 * sin(13 * t + seed + x * 0.035) + 0.09 * cos(23 * t - seed)
        )
        left.append((x - h * dy / sz, y + h * dx / sz))
        right.append((x + h * dy / sz, y - h * dx / sz))
      self.ink.append(path(pts_d(left + right[::-1]), color, opacity))

  def patch(self, lonlat_knots, color: str, opacity: float = 1.0, steps: int = 4) -> None:
    ring = self._smooth_3d(lonlat_knots, True, steps)
    self._emit_ring_patch(ring, color, opacity)

  def line(self, lonlat_knots, width_px: float, color: str, opacity: float = 1.0, steps: int = 6) -> None:
    chain = self._smooth_3d(lonlat_knots, False, steps)
    self._emit_chain_ribbon(chain, width_px, color, opacity, seed=lonlat_knots[0][0] * 0.11)

  def scarp(
      self,
      lonlat_knots,
      width_px: float,
      highlight_col: str,
      shadow_col: str,
      opacity: float = 0.88,
      steps: int = 6,
  ) -> None:
    """Jagged lobate thrust-fault scarp: cast shadow face paired with sunlit crest."""
    chain = self._smooth_3d(lonlat_knots, False, steps)
    for seg in self._clip_open_front(chain):
      xy = [(v[0] * self.radius, v[1] * self.radius) for v in seg]
      n = len(xy) - 1
      if n < 1:
        continue
      sh_pts_l, sh_pts_r = [], []
      hi_pts_l, hi_pts_r = [], []
      for j, (x, y) in enumerate(xy):
        a, b = xy[max(0, j - 1)], xy[min(j + 1, n)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        sz = hypot(dx, dy) or 1.0
        nx, ny = -dy / sz, dx / sz
        # Orient highlight toward sunlight
        if nx * self.sun_sx + ny * self.sun_sy < 0:
          nx, ny = -nx, -ny
        t = j / n
        z_fade = max(0.0, min(1.0, seg[j][2] * 2.8 + 0.18))
        jag = 1.0 + 0.24 * sin(17 * t + x * 0.04) + 0.12 * cos(29 * t + y * 0.05)
        w = width_px * (sin(pi * t) ** 0.50) * (0.25 + 0.75 * z_fade) * jag
        hi_pts_l.append((x + nx * 0.55 * w, y + ny * 0.55 * w))
        hi_pts_r.append((x - nx * 0.08 * w, y - ny * 0.08 * w))
        sh_pts_l.append((x - nx * 0.05 * w, y - ny * 0.05 * w))
        sh_pts_r.append((x - nx * 0.95 * w, y - ny * 0.95 * w))
      self.ink.append(path(pts_d(sh_pts_l + sh_pts_r[::-1]), shadow_col, opacity))
      self.ink.append(path(pts_d(hi_pts_l + hi_pts_r[::-1]), highlight_col, opacity * 0.88))

  def _cap_ring(
      self,
      lon_deg: float,
      lat_deg: float,
      deg_r: float,
      n: int = 32,
      rough: float = 0.04,
      shift_screen: tuple[float, float] = (0.0, 0.0),
  ) -> list[tuple[float, float, float]]:
    center, east, north = self._tangent_basis(lon_deg, lat_deg)
    ang_r = radians(deg_r)
    ring = []
    for k in range(n):
      t = tau * k / n
      rv = 1.0 + rough * (sin(3 * t + lat_deg * 0.11) + 0.56 * cos(5 * t - lon_deg * 0.13) + 0.25 * sin(8 * t + lon_deg * 0.07))
      v = self._rot_vec(*self._cap_vec(center, east, north, ang_r, t, rv))
      if shift_screen[0] or shift_screen[1]:
        v = (v[0] + shift_screen[0], v[1] + shift_screen[1], v[2])
      ring.append(v)
    return ring

  def _cap_arc_chain(
      self,
      lon_deg: float,
      lat_deg: float,
      deg_r: float,
      start_t: float,
      span_t: float,
      n: int = 18,
      rough: float = 0.05,
      seed: float = 0.0,
  ) -> list[tuple[float, float, float]]:
    center, east, north = self._tangent_basis(lon_deg, lat_deg)
    ang_r = radians(deg_r)
    chain = []
    for k in range(n + 1):
      t = start_t + span_t * (k / n)
      rv = 1.0 + rough * (sin(4 * t + seed) + 0.55 * cos(7 * t - seed * 1.4) + 0.26 * sin(13 * t + seed))
      chain.append(self._rot_vec(*self._cap_vec(center, east, north, ang_r, t, rv)))
    return chain

  def dab(self, lon_deg: float, lat_deg: float, deg_r: float, color: str, opacity: float = 1.0, rough: float = 0.04) -> None:
    ring = self._cap_ring(lon_deg, lat_deg, deg_r, n=32, rough=rough)
    self._emit_ring_patch(ring, color, opacity)

  def _sun_screen_angle_on_cap(self, lon_deg: float, lat_deg: float) -> tuple[float, float]:
    """Return tangent-plane angle facing screen sunlight + screen-space offset scale."""
    center, east, north = self._tangent_basis(lon_deg, lat_deg)
    re = self._rot_vec(*east)
    rn = self._rot_vec(*north)
    dot_e = re[0] * self.sun_sx + re[1] * self.sun_sy
    dot_n = rn[0] * self.sun_sx + rn[1] * self.sun_sy
    return atan2(dot_n, dot_e), hypot(dot_e, dot_n)

  def crater(
      self,
      lon_deg: float,
      lat_deg: float,
      deg_r: float,
      rim_col: str,
      floor_col: str | None = None,
      *,
      central_peak: bool = False,
      terraced: bool = False,
      opacity: float = 0.90,
  ) -> None:
    """Sculpted crescent-lit impact crater with optional terrace & central peak."""
    rc = self._rot_vec(*self._ll_to_vec(lon_deg, lat_deg))
    if rc[2] < 0.04:
      return
    fade = min(1.0, (rc[2] - 0.02) / 0.18)
    sun_ang, _ = self._sun_screen_angle_on_cap(lon_deg, lat_deg)
    rad_shift = radians(deg_r) * 0.20

    # Soft weathered outer ejecta apron
    self._emit_ring_patch(
        self._cap_ring(lon_deg, lat_deg, deg_r * 1.32, n=28, rough=0.09),
        rim_col,
        0.16 * opacity * fade,
    )
    # Recessed floor base
    base_floor = floor_col or self.ink_color
    self._emit_ring_patch(
        self._cap_ring(lon_deg, lat_deg, deg_r * 0.96, n=28, rough=0.055),
        base_floor,
        0.72 * opacity * fade,
    )
    # Shaded interior bowl cast from sunlit rim edge (away from upper-right Sun)
    self._emit_ring_patch(
        self._cap_ring(
            lon_deg,
            lat_deg,
            deg_r * 0.78,
            n=26,
            rough=0.06,
            shift_screen=(self.sun_sx * rad_shift * 0.72, self.sun_sy * rad_shift * 0.72),
        ),
        self.ink_color,
        0.72 * opacity * fade,
    )
    # Sunlit inner wall crescent (opposite sunlight, catching rays inside the bowl)
    wall_w = max(1.4, self.radius * radians(deg_r) * 0.19)
    self._emit_chain_ribbon(
        self._cap_arc_chain(lon_deg, lat_deg, deg_r * 0.88, sun_ang + pi - 1.18, 2.36, n=18, rough=0.05, seed=lon_deg),
        wall_w,
        rim_col,
        0.84 * opacity * fade,
        taper_pow=0.65,
        seed=lat_deg,
    )
    # Crisp sunlit outer rim crest highlight (facing sunlight)
    rim_w = max(1.2, self.radius * radians(deg_r) * 0.14)
    self._emit_chain_ribbon(
        self._cap_arc_chain(lon_deg, lat_deg, deg_r * 1.03, sun_ang - 1.12, 2.24, n=18, rough=0.045, seed=lat_deg),
        rim_w,
        self.ejecta_core,
        0.62 * opacity * fade,
        taper_pow=0.68,
        seed=lon_deg,
    )
    # Optional terraced slump wall arc
    if terraced and deg_r >= 4.0:
      self._emit_chain_ribbon(
          self._cap_arc_chain(lon_deg, lat_deg, deg_r * 0.66, sun_ang + pi - 0.90, 1.80, n=14, rough=0.05, seed=lon_deg + 1.5),
          max(1.0, rim_w * 0.72),
          rim_col,
          0.56 * opacity * fade,
          taper_pow=0.72,
      )
    # Optional sunlit central peak
    if central_peak and deg_r >= 4.5:
      self._emit_ring_patch(
          self._cap_ring(lon_deg, lat_deg, deg_r * 0.19, n=16, rough=0.14),
          self.ink_color,
          0.65 * fade,
      )
      self._emit_ring_patch(
          self._cap_ring(
              lon_deg,
              lat_deg,
              deg_r * 0.13,
              n=14,
              rough=0.12,
              shift_screen=(self.sun_sx * rad_shift * 0.18, self.sun_sy * rad_shift * 0.18),
          ),
          rim_col,
          0.90 * fade,
      )

  def pit(self, lon_deg: float, lat_deg: float, deg_r: float, tint: str) -> None:
    self.crater(lon_deg, lat_deg, deg_r, tint, central_peak=(deg_r > 5.8), terraced=(deg_r > 5.2), opacity=0.88)

  def basin(
      self,
      lon_deg: float,
      lat_deg: float,
      deg_r: float,
      core_color: str,
      ring_color: str,
      rings=(1.32, 1.72, 2.12),
      opacity: float = 0.85,
  ) -> None:
    """Callisto-grade multi-ring basin with broken weathered concentric wrinkle ridges."""
    rc = self._rot_vec(*self._ll_to_vec(lon_deg, lat_deg))
    if rc[2] < 0.04:
      return
    fade = min(1.0, (rc[2] - 0.02) / 0.18)
    sun_ang, _ = self._sun_screen_angle_on_cap(lon_deg, lat_deg)
    rad_shift = radians(deg_r) * 0.16

    # Outer weathered ejecta apron
    self._emit_ring_patch(
        self._cap_ring(lon_deg, lat_deg, deg_r * rings[-1] * 0.94, n=40, rough=0.075),
        ring_color,
        0.19 * fade,
    )
    # Recessed smooth volcanic basin floor
    self._emit_ring_patch(
        self._cap_ring(lon_deg, lat_deg, deg_r, n=36, rough=0.06),
        core_color,
        opacity * fade,
    )
    # Subtle off-center shadowed depression
    self._emit_ring_patch(
        self._cap_ring(
            lon_deg,
            lat_deg,
            deg_r * 0.62,
            n=28,
            rough=0.07,
            shift_screen=(self.sun_sx * rad_shift * 0.55, self.sun_sy * rad_shift * 0.55),
        ),
        self.ink_color,
        0.54 * fade,
    )
    # Inner floor highlight crescent catching sunlight
    self._emit_chain_ribbon(
        self._cap_arc_chain(lon_deg, lat_deg, deg_r * 0.86, sun_ang + pi - 1.25, 2.50, n=22, rough=0.06, seed=lon_deg),
        max(2.0, self.radius * radians(deg_r) * 0.11),
        self.ejecta_core,
        0.42 * fade,
        taper_pow=0.68,
    )
    # Broken organic concentric wrinkle-ridge arcs (no rigid bullseye rings!)
    for j, mult in enumerate(rings):
      rr = deg_r * mult
      base_w = max(1.8, (5.2 - 1.05 * j) * (self.radius / 222.0))
      for seg_idx, (start, span) in enumerate(((0.14, 1.55), (2.06, 0.92), (3.32, 1.48), (5.08, 0.88))):
        st = start + j * 1.18 + 0.25 * sin(lon_deg + seg_idx)
        chain = self._cap_arc_chain(lon_deg, lat_deg, rr, st, span, n=16, rough=0.055, seed=j * 2.1 + seg_idx)
        self._emit_chain_ribbon(
            chain,
            base_w,
            ring_color if seg_idx % 2 == 0 else core_color,
            (0.84 - 0.15 * j) * fade,
            taper_pow=0.62,
            seed=j + seg_idx * 1.7,
        )
        if j < 2 and seg_idx in (0, 2):
          # Fine dark scarp shadow hugging the ridge arc
          shadow_chain = self._cap_arc_chain(lon_deg, lat_deg, rr * 0.955, st + 0.06, span * 0.9, n=14, rough=0.055, seed=j * 2.1 + seg_idx)
          self._emit_chain_ribbon(
              shadow_chain,
              max(1.2, base_w * 0.52),
              self.ink_color,
              0.52 * fade,
              taper_pow=0.65,
          )

  def ejecta(self, lon_deg: float, lat_deg: float, deg_r: float, color: str, ray_dirs) -> None:
    """Feathered, branching irregular rayed impact crater with secondary micro-pits."""
    rc = self._rot_vec(*self._ll_to_vec(lon_deg, lat_deg))
    if rc[2] < 0.05:
      return
    fade = min(1.0, (rc[2] - 0.03) / 0.18)
    center, east, north = self._tangent_basis(lon_deg, lat_deg)
    for j, (dlo, dla) in enumerate(ray_dirs):
      ray_ang = atan2(dla, dlo)
      ray_len = radians(hypot(dlo, dla))
      # Organic slightly curved tapered primary streamer
      chain = []
      for k in range(13):
        u = k / 12.0
        bend = 0.09 * sin(u * pi) * (1.0 if j % 2 == 0 else -1.0) + 0.04 * sin(u * 9.0 + j)
        a_u = ray_ang + bend
        chain.append(self._rot_vec(*self._cap_vec(center, east, north, ray_len * u, a_u, 1.0)))
      w = (2.1 + 1.35 * ((j * 3) % 4) / 3.0) * (self.radius / 222.0)
      self._emit_chain_ribbon(chain, w, color, (0.68 - 0.08 * (j % 3)) * fade, taper_pow=0.82, seed=j * 1.9)
      # Secondary branching sub-ray on longer rays
      if j % 2 == 0 and ray_len > radians(12.0):
        sub_chain = []
        for k in range(8):
          u = 0.25 + 0.65 * (k / 7.0)
          a_u = ray_ang + (0.22 if j % 4 == 0 else -0.22) * ((k / 7.0) ** 0.9)
          sub_chain.append(self._rot_vec(*self._cap_vec(center, east, north, ray_len * u, a_u, 1.0)))
        self._emit_chain_ribbon(sub_chain, w * 0.55, self.ejecta_core, 0.44 * fade, taper_pow=0.90, seed=j + 3.1)
    # Sculpted bright ejecta blanket & crater bowl
    self._emit_ring_patch(self._cap_ring(lon_deg, lat_deg, deg_r * 1.55, n=26, rough=0.16), color, 0.40 * fade)
    self._emit_ring_patch(self._cap_ring(lon_deg, lat_deg, deg_r, n=24, rough=0.13), color, 0.92 * fade)
    self._emit_ring_patch(self._cap_ring(lon_deg, lat_deg, deg_r * 0.46, n=18, rough=0.09), self.ejecta_core, 0.96 * fade)
    self._emit_ring_patch(
        self._cap_ring(
            lon_deg,
            lat_deg,
            deg_r * 0.26,
            n=14,
            rough=0.08,
            shift_screen=(-self.sun_sx * radians(deg_r) * 0.14, -self.sun_sy * radians(deg_r) * 0.14),
        ),
        self.ink_color,
        0.55 * fade,
    )


def jet_stroke(project, knots, color: str, opacity: float, *, steps: int = 5) -> str:
  """Ink a cloud from (along wind, across wind, half-width) control points.

  Project both edges through the parent jet so a nib can curl into a vortex
  and narrow at the horizon without drifting off the underlying cloud.
  """
  upper, lower = [], []
  for u, v, width in contour(knots, steps=steps):
    h = max(0., width)
    upper.append(project(u, v - h))
    lower.append(project(u, v + h))
  return path(pts_d(upper + lower[::-1]), color, opacity)


def rotating_cloud(svg: str, phase: float, x: float, y: float) -> str:
  """Carry a painted storm along a parallel, flattening and fading at the limb."""
  rho = sqrt(RADIUS**2 - y*y)
  start = atan2(x, sqrt(rho*rho - x*x))
  longitude = phase + start
  depth = cos(longitude)
  if depth <= 0:
    return ""
  stretch = depth / cos(start)
  translate = rho * sin(longitude) - stretch * x
  # The storm is a tangent-plane cutout. Fade it at grazing angles where
  # that approximation would otherwise leave a thin strip at the limb.
  t = min(1, depth / .28)
  opacity = t*t*(3 - 2*t)
  return f'<g opacity="{opacity:.5f}" transform="translate({translate:.4f} 0) scale({stretch:.5f} 1)">{svg}</g>'
