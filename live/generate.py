"""Export projection, animation periods and globe shapes for live/camera.h."""
from math import radians

from solar.base import FPS, RADIUS
from solar.catalog import list_wallpapers
from solar.geometry import CAM_Z, CX, CY, ORBITS, ROLL_DEG, SYSTEM_FRAMES, TILT_Y
from solar.nebula import FLOW_FRAMES
from solar.orbits import SCALES
from solar.planets.saturn import OBLATE as SATURN_OBLATE

print('#pragma once')
print('static const char *const stems[] = {')
for wp in list_wallpapers():
    print(f'    "{wp.stem}",')
print('};')
print('#ifdef SOLAR_RENDER')
print(f'enum {{ SUN_X={CX}, SUN_Y={CY}, CAMERA_Z={CAM_Z}, ROLL={ROLL_DEG}, PERIOD={SYSTEM_FRAMES // FPS} }};')
print(f'static const double flow_period = {FLOW_FRAMES / FPS};')
print(f'static const double tilt_y = {TILT_Y};')
print('static const struct orbit {double distance, radius, turns, phase, portrait, oblate, tilt;} orbits[] = {')
for wp, orbit in zip(list_wallpapers(), ORBITS):
    oblate = SATURN_OBLATE if wp.slug == 'saturn' else 1.0
    tilt_rad = radians(wp.axial_tilt_deg)
    vals = (*orbit, RADIUS * SCALES[wp.slug], oblate, round(tilt_rad, 8))
    print('    {' + ', '.join(map(str, vals)) + '},')
print('};\n#endif')
