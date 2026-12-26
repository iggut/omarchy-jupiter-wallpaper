"""Camera, paths and solar illumination shared by both compositions."""

from dataclasses import dataclass
from math import atan2, cos, degrees, hypot, radians, sin, sqrt, tau

from .base import FPS, RADIUS
from .lighting import Sun

SYSTEM_FRAMES = 96 * FPS

# Tilt the orbital plane up towards the right. The optical centre sits above
# the frame centre to leave room for the larger, near side of each orbit.
CX, CY = 960, 503
CAM_Z = 5500
TILT_Y = 0.415
ROLL_DEG = -16
_CS_R, _SN_R = cos(radians(ROLL_DEG)), sin(radians(ROLL_DEG))

# Opening longitudes keep the full moon systems clear of neighbouring
# planets and the canvas edge throughout the 96-second loop.
# Orbit radius, apparent globe radius, turns per loop, longitude.
ORBITS = (
    (177, 24, 3, 352),
    (262, 36, 2, 294),
    (347, 44, 1, 229),
    (425, 32, 1, 293),
    (542, 96, 1, 155),
    (652, 78, 1, 350),
    (752, 52, 1, 258),
    (835, 53, 1, 54),
)


# Visible rotation periods in hours (cloud-top super-rotation ~96 h / 4 d for Venus,
# whose hidden solid crust rotates retrograde in 5832.5 h / 243 d; averaged for gas giants).
# Cube-root compression separates all tiers (Mercury 1 < Sun 2 < Venus clouds 3 <
# Earth/Mars 4 < Uranus/Neptune 5 < Saturn/Jupiter 6) at a calm desktop pace.
# Venus already advects its clouds in the retrograde direction.
SIDEREAL_HOURS = (1407.6, 96.0, 23.9345, 24.6229, 9.925, 10.656, 17.24, 16.11)
SPIN_TURNS = tuple(max(1, round(6 * (9.925 / hours) ** (1 / 3))) for hours in SIDEREAL_HOURS)


def surface_frame(planet, frame: float) -> float:
  """Map the system clock to one turn in the painter's native coordinates."""
  turns = SPIN_TURNS[planet.index - 1]
  if planet.slug == "uranus":
    turns = -turns
  return (turns * frame % SYSTEM_FRAMES) * planet.surface_frames / SYSTEM_FRAMES


def project_3d(wx: float, wy: float, wz: float) -> tuple[float, float, float]:
  """Project world (x, y-up, z-toward-camera) into screen coordinates and scale."""
  scale = CAM_Z / (CAM_Z - wz)
  x, y = wx * scale, (wz * TILT_Y - wy) * scale
  return CX + x * _CS_R - y * _SN_R, CY + x * _SN_R + y * _CS_R, scale


def planet_position(idx: int, slow: float, stage: float = 1) -> tuple[float, float, float, float]:
  """Return screen centre, projected radius and depth at a given orbital phase."""
  orbit, size, turns, phase = ORBITS[idx]
  a = radians(phase) + turns * slow
  orbit *= stage
  z = orbit * sin(a)
  x, y, perspective = project_3d(orbit * cos(a), 0, z)
  return x, y, size * perspective, z


def _sun_elevation(x: float, y: float, z: float) -> float:
  # Undo screen roll and perspective. The flattened orbital plane is the
  # projection of a circle with inclination acos(TILT_Y) from face-on.
  scale = CAM_Z / (CAM_Z - z)
  px = (x - CX) / scale
  py = (y - CY) / scale
  depth = z * sqrt(1 - TILT_Y**2)
  distance = sqrt(px**2 + py**2 + depth**2)
  if not distance:
    return 0
  # Dot product of planet-to-Sun and planet-to-camera unit vectors.
  return (distance**2 - CAM_Z * depth) / (distance * hypot(hypot(px, py), CAM_Z - depth))


@dataclass(frozen=True)
class View:
  """A globe's position in the orrery and its local-to-screen transform."""
  x: float
  y: float
  scale: float
  z: float
  tilt: float

  @classmethod
  def at_frame(cls, planet, frame):
    phase = tau * (frame % SYSTEM_FRAMES) / SYSTEM_FRAMES
    x, y, radius, z = planet_position(planet.index - 1, phase)
    return cls(x, y, radius/RADIUS, z, planet.axial_tilt_deg)

  def sun(self, offset=(0., 0., 0.)):
    x, y, z = self.project(offset)
    return Sun(degrees(atan2(CY-y, CX-x)) - self.tilt, _sun_elevation(x, y, z))

  def project(self, offset):
    u, v, depth = offset
    tilt = radians(self.tilt)
    return (self.x + self.scale * (u*cos(tilt) - v*sin(tilt)),
            self.y + self.scale * (u*sin(tilt) + v*cos(tilt)),
            self.z + self.scale * depth)
