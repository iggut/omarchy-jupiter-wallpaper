from math import *
import concurrent.futures as cf, os, subprocess as sp, sys
from pathlib import Path
import planet

N = 165
ORDER = [6, 0, 7, 1, 9, 2, 8, 4, 3, 12, 5, 11, 10]
SHEET_PATH = Path('/home/iggut/.gemini/antigravity/brain/321f95c3-39b4-4c4b-a0bc-ecea83bd6070/scratch/intro/jupiter_sheet.png')


def clamp(t):
  return 0.0 if t <= 0.0 else 1.0 if t >= 1.0 else t


def spring(t):
  t = clamp(t)
  return 1.0 - (1.0 - t) ** 4 * cos(3.0 * pi * t)


def back_out(t, s):
  t = clamp(t)
  return 1.0 + (s + 1.0) * (t - 1.0) ** 3 + s * (t - 1.0) ** 2


def params(k):
  disc = spring((k - 6) / 30.0)
  dy = 470.0 * (1.0 - back_out((k - 30) / 26.0, 1.4))
  ts = clamp((k - 48) / 22.0)
  storm = max(0.0, back_out(ts, 2.2))
  spin = -((1.0 - ts) ** 3) * 300.0
  sprites = [0.0] * len(planet.moons)
  for j, idx in enumerate(ORDER):
    sprites[idx] = max(0.0, back_out((k - (52.0 + 3.5 * j)) / 14.0, 2.4))
  stars = [max(0.0, back_out((k - (96.0 + 4.0 * i)) / 12.0, 3.0)) for i in range(5)]
  return {
      'disc': disc,
      'dy': dy,
      'storm': storm,
      'spin': spin,
      'sprites': sprites,
      'stars': stars,
  }


def frame(k):
  if k == N - 1:
    return planet.scene(0)
  lf = (k - (N - 1)) * 0.8
  return planet.scene(lf, params(k))


def render_png(k):
  return sp.check_output(['rsvg-convert'], input=frame(k))


def make_sheet():
  SHEET_PATH.parent.mkdir(parents=True, exist_ok=True)
  indices = list(range(0, N, 6))
  with cf.ThreadPoolExecutor(6) as pool, sp.Popen(
      [
          'ffmpeg', '-loglevel', 'error', '-y', '-f', 'image2pipe', '-c:v', 'png', '-i', '-',
          '-vf', 'scale=480:-1,tile=7x4', '-frames:v', '1', str(SHEET_PATH),
      ],
      stdin=sp.PIPE,
  ) as enc:
    for png in pool.map(render_png, indices):
      enc.stdin.write(png)
  assert enc.returncode == 0


def build_video():
  with cf.ThreadPoolExecutor(6) as pool, sp.Popen(
      'ffmpeg -loglevel error -y -framerate 30 -f image2pipe -c:v png -i - '
      '-vf scale=out_color_matrix=smpte170m:out_range=tv,format=yuv420p '
      '-c:v libx264 -threads 10 -preset veryfast -crf 12 -profile:v high -level:v 6.0 '
      '-g 240 -bf 0 -sc_threshold 0 -colorspace smpte170m -color_primaries smpte170m '
      '-color_trc smpte170m -color_range tv '
      '-x264-params colorprim=smpte170m:transfer=smpte170m:colormatrix=smpte170m '
      '-movflags +faststart+write_colr 5-jupiter-intro.mp4'.split(),
      stdin=sp.PIPE,
  ) as enc:
    for png in pool.map(render_png, range(N)):
      enc.stdin.write(png)
  assert enc.returncode == 0


def main():
  os.chdir(Path(__file__).parent)
  if 'sheet' in sys.argv:
    make_sheet()
  else:
    build_video()


if __name__ == '__main__':
  main()
