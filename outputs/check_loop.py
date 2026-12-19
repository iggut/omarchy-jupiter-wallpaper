"""Check the rendered cycle and the actual encoded transition at the Red Spot."""
from math import cos, radians, sin
from pathlib import Path
from statistics import median
import subprocess as sp

import intro
import planet


def rendered_frame(f, atmosphere_frame):
  # Bypass scene's modulo, which would mask a discontinuous arm or belt.
  return sp.check_output(['rsvg-convert'], input=planet.draw_frame(f, atmosphere_frame))


def check_region(pixels, size, offsets, label):
  # Entry k covers frame k-1 to k, including the wrap at zero.
  def change(k):
    a, b = ((k-1) % planet.LOOP_FRAMES)*size, (k % planet.LOOP_FRAMES)*size
    return sum(abs(pixels[a+i] - pixels[b+i]) for i in offsets) / len(offsets)

  for k in range(0, planet.LOOP_FRAMES, planet.FAST_FRAMES):
    nearby = median(change(k+j) for j in range(-5, 6) if j)
    step = change(k)
    print(f'{label} RGB change at frame {k} {step:.3f}, nearby median {nearby:.3f}')
    if nearby <= 0 or not .8 <= step / nearby <= 1.2:
      raise ValueError(f'{label} hesitates or jumps at frame {k}')


def check_storm(video):
  # Isolate the eye and collar so a discontinuity in one cannot be hidden
  # by the other. Both handoffs have the same storm position and tilt.
  width, height = 288, 176
  size = width * height * 3
  pixels = sp.check_output([
      'ffmpeg', '-v', 'error', '-i', str(video), '-vf',
      f'crop={width}:{height}:1920:1464', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-',
  ])
  if len(pixels) != planet.LOOP_FRAMES * size:
    raise ValueError(f'Expected {planet.LOOP_FRAMES} decoded frames')
  eye, collar = [], []
  c, s = cos(radians(9)), sin(radians(9))
  for row in range(height):
    for col in range(width):
      x, y = (col - width/2)/2, (row - height/2)/2
      u, v = c*x - s*y, s*x + c*y
      i = 3*(row*width + col)
      if abs(x) < 28 and abs(y) < 11:
        eye.extend((i, i+1, i+2))
      elif (u/48)**2 + (v/24)**2 > 1 and (u/62)**2 + (v/34)**2 <= 1:
        collar.extend((i, i+1, i+2))
  check_region(pixels, size, eye, 'Eye')
  check_region(pixels, size, collar, 'Collar')


def main():
  for f in (0, .5):
    # Test both eight-second handoffs without resetting the leaving cycle.
    for boundary in (planet.FAST_FRAMES, planet.LOOP_FRAMES):
      incoming = planet.scene(boundary + f)
      outgoing = rendered_frame(f + planet.FAST_FRAMES, boundary + f)
      if sp.check_output(['rsvg-convert'], input=incoming) != outgoing:
        raise ValueError(f'Unwrapped scene fails to repeat at frame {boundary + f}')
  if planet.scene(0) == planet.scene(planet.FAST_FRAMES):
    raise ValueError('The atmosphere repeats too soon')
  if intro.frame(intro.N - 1) != planet.scene(0):
    raise ValueError('The intro does not land on the loop pose')
  check_storm(Path(__file__).with_name('5-jupiter.mp4'))


if __name__ == '__main__':
  main()
