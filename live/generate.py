"""Export the exact projection and portrait scales used to paint the videos."""
from solar.catalog import list_wallpapers
from solar.geometry import ORBITS, CX, CY, CAM_Z, TILT_Y, ROLL_DEG, SYSTEM_FRAMES
from solar.base import RADIUS, FPS
from solar.orbits import SCALES

print('#pragma once')
print('static const char *const stems[] = {')
for wp in list_wallpapers():
    print(f'    "{wp.stem}",')
print('};')
print('#ifdef SOLAR_RENDER')
print(f'enum {{ SUN_X={CX}, SUN_Y={CY}, CAMERA_Z={CAM_Z}, ROLL={ROLL_DEG}, PERIOD={SYSTEM_FRAMES//FPS} }};')
print(f'static const double tilt_y = {TILT_Y};')
print('static const struct orbit {double distance, radius, turns, phase, portrait;} orbits[] = {')
for wp, orbit in zip(list_wallpapers(), ORBITS):
    print('    {' + ', '.join(map(str, (*orbit, RADIUS*SCALES[wp.slug]))) + '},')
print('};\n#endif')
