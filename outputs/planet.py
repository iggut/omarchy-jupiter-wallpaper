from math import *
import random, re, subprocess as sp, concurrent.futures as cf, sys, os
from pathlib import Path

D = '#181826'


def path(d, c=D, op=1):
  op_a = f' fill-opacity="{op:.2f}"' if op != 1 else ''
  return f'<path fill="{c}"{op_a} d="{d}"/>'


def oval(x, y, r, h, c=D, op=1):
  op_a = f' fill-opacity="{op:.2f}"' if op != 1 else ''
  return f'<ellipse cx="{x}" cy="{y}" rx="{r}" ry="{h}" fill="{c}"{op_a}/>'


def grad(i, a, b, atr=''):
  return f'<linearGradient id="{i}" {atr}><stop stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>'


def group(t, s):
  return f'<g transform="{t}">{s}</g>'


def strokes(ds, c, w, op=1, extra=''):
  if not ds:
    return ''
  op_a = f' stroke-opacity="{op:.2f}"' if op != 1 else ''
  ex = f' {extra}' if extra else ''
  return f'<path d="{ds}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"{op_a}{ex}/>'


def ll2xyz(lat, lon):
  la, lo = radians(lat), radians(lon)
  return cos(la) * sin(lo), -sin(la), cos(la) * cos(lo)


def xyz2ll(x, y, z):
  return degrees(asin(max(-1.0, min(1.0, -y)))), degrees(atan2(x, z))


def proj(lat, lon, rot=0):
  la, lo = radians(lat), radians(lon + rot)
  return cos(la) * sin(lo), -sin(la), cos(la) * cos(lo)


def in_eye_zone(lat, lon):
  x, y, z = proj(lat, lon, 0)
  return z <= 0.16 or (abs(24 * x) < 13 and -10 < 24 * y < 8)


def spot(lat, lon, R, rot, c, op=1, dx=0, dy=0):
  x, y, z = proj(lat, lon, rot)
  if z <= 0.04:
    return ''
  return (
      f'<ellipse transform="translate({24 * x + dx:.2f} {24 * y + dy:.2f}) '
      f'rotate({degrees(atan2(y, x)):.1f})" rx="{R * z:.2f}" ry="{R:.2f}" '
      f'fill="{c}" fill-opacity="{op:.2f}"/>'
  )


def slerp_pts(a, b, n=24):
  ax, ay, az = ll2xyz(*a)
  bx, by, bz = ll2xyz(*b)
  dot = max(-1.0, min(1.0, ax * bx + ay * by + az * bz))
  om = acos(dot)
  if om < 1e-6:
    return [a, b]
  so = sin(om)
  pts = []
  for k in range(n + 1):
    t = k / n
    wa, wb = sin((1 - t) * om) / so, sin(t * om) / so
    pts.append(xyz2ll(wa * ax + wb * bx, wa * ay + wb * by, wa * az + wb * bz))
  return pts


def sphline(latlons, rot, c, w, op=1, extra='', sub=24):
  if len(latlons) < 2:
    return ''
  samples = []
  if sub > 1:
    for a, b in zip(latlons, latlons[1:]):
      seg = slerp_pts(a, b, sub)
      if samples:
        samples.extend(seg[1:])
      else:
        samples.extend(seg)
  else:
    samples = latlons
  runs = []
  cur = []
  prev = None
  for lat, lon in samples:
    x, y, z = proj(lat, lon, rot)
    if z > 0:
      if prev is not None and prev[2] <= 0:
        t = prev[2] / (prev[2] - z)
        lx = prev[0] + t * (x - prev[0])
        ly = prev[1] + t * (y - prev[1])
        cur.append((24 * lx, 24 * ly))
      cur.append((24 * x, 24 * y))
    else:
      if prev is not None and prev[2] > 0:
        t = prev[2] / (prev[2] - z)
        lx = prev[0] + t * (x - prev[0])
        ly = prev[1] + t * (y - prev[1])
        cur.append((24 * lx, 24 * ly))
      if len(cur) >= 2:
        runs.append(cur)
      cur = []
    prev = (x, y, z)
  if len(cur) >= 2:
    runs.append(cur)
  ds = ' '.join(
      'M' + ' L'.join(f'{px:.2f},{py:.2f}' for px, py in run)
      for run in runs
  )
  return strokes(ds, c, w, op, extra)


def smallcircle(clat, clon, ang, n=96):
  ar = radians(ang)
  sa, ca = sin(ar), cos(ar)
  cla, clo = radians(clat), radians(clon)
  sx, cx = sin(cla), cos(cla)
  sy, cy = sin(clo), cos(clo)
  pts = []
  for k in range(n + 1):
    phi = tau * k / n
    x0, y0, z0 = sa * cos(phi), sa * sin(phi), ca
    y1 = y0 * cx - z0 * sx
    z1 = y0 * sx + z0 * cx
    x2 = x0 * cy + z1 * sy
    z2 = -x0 * sy + z1 * cy
    pts.append(xyz2ll(x2, y1, z2))
  return pts


def sphpoly(corners, rot, c, op=1, sub=18):
  pts = []
  for a, b in zip(corners, corners[1:] + corners[:1]):
    pts.extend(slerp_pts(a, b, sub)[:-1])
  verts = []
  for lat, lon in pts:
    x, y, z = proj(lat, lon, rot)
    if z <= 0:
      n = hypot(x, y) or 1.0
      x, y = 1.08 * x / n, 1.08 * y / n
    verts.append(f'{24 * x:.2f},{24 * y:.2f}')
  return 'M' + ' '.join(verts) + 'Z'


def ray_crater(lat, lon, R, rot, spot_c, ray_c, n_rays, seed, r_lo=8, r_hi=14, ray_op=0.75):
  rng = random.Random(seed)
  out = spot(lat, lon, R, rot, spot_c)
  for k in range(n_rays):
    az = tau * (k + rng.uniform(-0.18, 0.18)) / n_rays
    dist = rng.uniform(r_lo, r_hi)
    dlat = dist * cos(az)
    dlon = dist * sin(az) / max(0.3, cos(radians(lat)))
    out += sphline([(lat, lon), (lat + dlat, lon + dlon)], rot, ray_c, 0.45, ray_op, sub=8)
  return out


def arm(r0, r1, sweep, wmax, phase, n=64, pw=0.6):
  L, R = [], []
  for k in range(n + 1):
    t = k / n
    r = r0 * (r1 / r0) ** t
    a = radians(phase + sweep * t)
    wd = wmax * sin(pi * t) ** pw * (1 - 0.35 * t)
    nx, ny = cos(a), sin(a)
    L.append((r * nx + nx * wd / 2, r * ny + ny * wd / 2))
    R.append((r * nx - nx * wd / 2, r * ny - ny * wd / 2))
  return 'M' + ' '.join(f'{x:.2f},{y:.2f}' for x, y in L + R[::-1]) + 'Z'


def blob(R, harm, n=144):
  pts = []
  for j in range(n):
    t = tau * j / n
    r = R + sum(a * sin(k * t + ph) for a, k, ph in harm)
    pts.append(f'{r * cos(t):.2f},{r * sin(t):.2f}')
  return 'M' + ' '.join(pts) + 'Z'


def fluid_arm(r0, r1, sweep, wmax, phase, w, r_amp=0.0, r_freq=2.0, r_spd=1, w_amp=0.0, w_freq=2.0, w_spd=1, ph_w=0.0, n=72, pw=0.6):
  L, R = [], []
  for k in range(n + 1):
    t = k / n
    rb = r0 * (r1 / r0) ** t
    r = rb + r_amp * sin(tau * r_freq * t - r_spd * w + ph_w) * sin(pi * t)
    wm = 1.0 + w_amp * sin(tau * w_freq * t - w_spd * w + ph_w)
    wd = max(0.15, wmax * wm * sin(pi * t) ** pw * (1 - 0.35 * t))
    a = radians(phase + sweep * t)
    nx, ny = cos(a), sin(a)
    L.append((r * nx + nx * wd / 2, r * ny + ny * wd / 2))
    R.append((r * nx - nx * wd / 2, r * ny - ny * wd / 2))
  return 'M' + ' '.join(f'{x:.2f},{y:.2f}' for x, y in L + R[::-1]) + 'Z'


def fluid_blob(R, harm, w, extra_ang=0.0, cres_angles=(), n=144):
  ea = radians(extra_ang)
  pts = []
  for j in range(n):
    t = tau * j / n
    r = R + sum(a * sin(k * (t + ea) + ph + spd * w) for a, k, ph, spd in harm)
    if cres_angles:
      r -= 1.1 * sum(exp(-(((t - tc + pi) % tau - pi) / 0.32) ** 2) for tc in cres_angles)
    pts.append(f'{r * cos(t):.2f},{r * sin(t):.2f}')
  return 'M' + ' '.join(pts) + 'Z'


def sample_svg_path(d, steps=12):
  toks = re.findall(r'[MLHVCSQTZmlhvcsqtz]|[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?', d)
  pts = []
  cur = start = (0.0, 0.0)
  last_c = last_q = None
  cmd = None
  i = 0
  while i < len(toks):
    if toks[i].isalpha():
      cmd = toks[i]
      i += 1
      if cmd in ('Z', 'z'):
        continue
    if cmd == 'M':
      cur = start = (float(toks[i]), float(toks[i + 1]))
      pts.append(cur)
      i += 2
      cmd = 'L'
    elif cmd == 'L':
      nxt = (float(toks[i]), float(toks[i + 1]))
      for k in range(1, steps + 1):
        t = k / steps
        pts.append((cur[0] + t * (nxt[0] - cur[0]), cur[1] + t * (nxt[1] - cur[1])))
      cur = nxt
      i += 2
      last_c = last_q = None
    elif cmd == 'V':
      nxt = (cur[0], float(toks[i]))
      pts.append(nxt)
      cur = nxt
      i += 1
      last_c = last_q = None
    elif cmd == 'H':
      nxt = (float(toks[i]), cur[1])
      pts.append(nxt)
      cur = nxt
      i += 1
      last_c = last_q = None
    elif cmd in ('Q', 'T'):
      if cmd == 'Q':
        c1 = (float(toks[i]), float(toks[i + 1]))
        nxt = (float(toks[i + 2]), float(toks[i + 3]))
        i += 4
      else:
        c1 = (2 * cur[0] - last_q[0], 2 * cur[1] - last_q[1]) if last_q else cur
        nxt = (float(toks[i]), float(toks[i + 1]))
        i += 2
      for k in range(1, steps + 1):
        t = k / steps
        mt = 1 - t
        pts.append((
            mt * mt * cur[0] + 2 * mt * t * c1[0] + t * t * nxt[0],
            mt * mt * cur[1] + 2 * mt * t * c1[1] + t * t * nxt[1],
        ))
      cur = nxt
      last_q = c1
      last_c = None
    elif cmd in ('C', 'S'):
      if cmd == 'C':
        c1 = (float(toks[i]), float(toks[i + 1]))
        c2 = (float(toks[i + 2]), float(toks[i + 3]))
        nxt = (float(toks[i + 4]), float(toks[i + 5]))
        i += 6
      else:
        c1 = (2 * cur[0] - last_c[0], 2 * cur[1] - last_c[1]) if last_c else cur
        c2 = (float(toks[i]), float(toks[i + 1]))
        nxt = (float(toks[i + 2]), float(toks[i + 3]))
        i += 4
      for k in range(1, steps + 1):
        t = k / steps
        mt = 1 - t
        pts.append((
            mt ** 3 * cur[0] + 3 * mt * mt * t * c1[0] + 3 * mt * t * t * c2[0] + t ** 3 * nxt[0],
            mt ** 3 * cur[1] + 3 * mt * mt * t * c1[1] + 3 * mt * t * t * c2[1] + t ** 3 * nxt[1],
        ))
      cur = nxt
      last_c = c2
      last_q = None
  return pts


BANDS = [
    'M-175 -167 Q-60 -140 16 -151 T174 -167 Q62 -137 16 -143 Q-60 -135 -175 -167',
    'M-210 -134 C-141 -116 -94 -126 -26 -116 S117 -115 213 -138 L212 -124 C132 -101 77 -112 54 -103 Q42 -99 62 -99 C-17 -92 -81 -116 -120 -109 Q-158 -106 -210 -120Z',
    'M-235 -91 C-162 -75 -157 -86 -87 -76 Q-49 -71 -30 -76 C-3 -82 16 -68 45 -70 S117 -66 235 -89 L235 -81 C114 -60 63 -62 37 -62 S-8 -76 -30 -70 C-81 -56 -124 -83 -165 -76 Q-193 -74 -235 -83Z',
    'M-233 -43 C-178 -42 -153 -28 -96 -37 C-63 -42 -30 -19 -8 -31 C-28 -25 -42 -40 -15 -39 C24 -38 41 -21 104 -32 Q135 -39 162 -33 T236 -45 V-18 C172 -2 157 -27 112 -14 S31 -13 14 -15 C-44 -24 -44 -6 -81 -19 Q-101 -26 -138 -19 T-233 -25Z',
    'M-216 0 Q-151 -4 -129 -8 T-53 -2 C-125 -10 -112 6 -216 0',
    'M-236 27 C-191 33 -165 22 -119 29 S-49 26 -29 31 C3 39 11 19 42 16 S99 30 143 24 Q191 16 235 24 V38 C156 23 131 53 64 40 S-5 55 -45 43 S-113 44 -154 39 T-236 40Z',
    'M-229 76 C-169 88 -132 60 -88 74 S-19 67 10 65 C55 64 92 69 122 59 Q168 48 230 62 V69 Q157 58 124 69 C71 83 47 71 14 77 S-59 92 -92 82 S-156 96 -229 84Z',
]
BAND_PTS = [sample_svg_path(b, 12) for b in BANDS]


def _sample_edge_grid(edge_pts):
  min_pt = min(edge_pts, key=lambda p: p[0])
  max_pt = max(edge_pts, key=lambda p: p[0])
  grid = []
  for j in range(241):
    gx = -240.0 + 2.0 * j
    if gx <= min_pt[0]:
      grid.append(min_pt[1])
    elif gx >= max_pt[0]:
      grid.append(max_pt[1])
    else:
      ys = []
      for (x0, y0), (x1, y1) in zip(edge_pts, edge_pts[1:]):
        if (x0 <= gx <= x1) or (x1 <= gx <= x0):
          if abs(x1 - x0) < 1e-6:
            ys.append(0.5 * (y0 + y1))
          else:
            t = (gx - x0) / (x1 - x0)
            ys.append(y0 + t * (y1 - y0))
      grid.append(sum(ys) / len(ys) if ys else min_pt[1])
  for _ in range(4):
    grid = [grid[0]] + [0.25 * grid[j - 1] + 0.5 * grid[j] + 0.25 * grid[j + 1] for j in range(1, 240)] + [grid[-1]]
  return grid


def build_band_profile(pts):
  imax = max(range(len(pts)), key=lambda k: pts[k][0])
  top_grid = _sample_edge_grid(pts[:imax + 1])
  bot_grid = _sample_edge_grid(list(reversed(pts[imax:])))
  return imax, top_grid, bot_grid


BAND_PROF = [build_band_profile(pts) for pts in BAND_PTS]


def prof_y(grid, x):
  idx = max(0.0, min(240.0, (x + 240.0) * 0.5))
  i0 = int(idx)
  i1 = min(240, i0 + 1)
  t = idx - i0
  return grid[i0] * (1.0 - t) + grid[i1] * t


BAND_AMB = [
    (1, 0.55, 165, 0.3),
    (-1, 0.75, 185, 1.4),
    (1, 0.65, 170, 2.6),
    (-1, 0.90, 200, 0.8),
    (1, 0.55, 155, 3.1),
    (-1, 0.85, 195, 2.0),
    (1, 0.75, 210, 4.2),
]

BAND_LANES = [
    (1, 0.50, 3, -1, 46, 2.2, 1.5),
    (2, 0.50, 4, 1, 38, 1.6, 1.1),
    (3, 0.34, 3, -1, 56, 2.5, 1.6),
    (3, 0.68, 4, 1, 46, 2.2, 1.4),
    (5, 0.50, 3, 1, 50, 2.3, 1.5),
    (6, 0.50, 3, -1, 48, 2.1, 1.4),
]

BELT_LANES = [
    (0, 1, 0.52, 3, 1, 32, 1.5, 1.1),
    (1, 2, 0.50, 3, -1, 36, 1.7, 1.3),
    (2, 3, 0.48, 4, 1, 38, 1.8, 1.3),
    (3, 5, 0.70, 3, -1, 40, 1.8, 1.3),
]


def warp_band_coupled(b_idx, w, dr_amb, amp_amb, wl_amb, ph_amb, band_xcs, belt_xcs):
  imax = BAND_PROF[b_idx][0]
  bx = band_xcs.get(b_idx, ())
  blx = belt_xcs.get(b_idx, ())
  out = []
  for k, (x, y) in enumerate(BAND_PTS[b_idx]):
    is_top = k <= imax
    side = -1.0 if is_top else 1.0
    g_mask = 1.0 - 0.90 * exp(-((x - 66.0) ** 2 / 4800.0 + (y - 44.0) ** 2 / 1100.0))
    dy = amp_amb * (
        0.72 * sin(tau * x / wl_amb - dr_amb * w + ph_amb + 0.03 * y)
        + 0.28 * sin(tau * x / (wl_amb * 0.58) - dr_amb * 2 * w + ph_amb * 1.7)
    )
    for xc, ln, push, dr in bx:
      dx = x - xc
      dy += side * push * exp(-(dx / (0.62 * ln)) ** 2)
    for xc, ln, tug, dr, pull_dir in blx:
      if (pull_dir < 0 and is_top) or (pull_dir > 0 and not is_top):
        dx = (x - (xc - dr * 8.0)) / (0.55 * ln)
        dy += pull_dir * tug * (exp(-dx * dx) - 0.35 * exp(-((dx + dr * 1.1) ** 2)))
    out.append(f'{x:.2f},{y + g_mask * dy:.2f}')
  return 'M' + ' '.join(out) + 'Z'


def taper_ribbon_var(pts, ws, pw=1.35):
  L, R = [], []
  m = len(pts) - 1
  for k, (px, py) in enumerate(pts):
    p0, p1 = pts[max(0, k - 1)], pts[min(m, k + 1)]
    tx, ty = p1[0] - p0[0], p1[1] - p0[1]
    ln = hypot(tx, ty) or 1.0
    nx, ny = -ty / ln, tx / ln
    hw = 0.5 * ws[k] * (max(0.0, sin(pi * k / m)) ** pw)
    L.append((px + nx * hw, py + ny * hw))
    R.append((px - nx * hw, py - ny * hw))
  return 'M' + ' '.join(f'{x:.2f},{y:.2f}' for x, y in L + R[::-1]) + 'Z'


def band_sliver_path(b_idx, frac, xc, ln, wmax, dr, n=26):
  _, top_g, bot_g = BAND_PROF[b_idx]
  pts, ws = [], []
  for k in range(n + 1):
    s = k / n
    x = xc - 0.5 * ln + ln * s
    yt, yb = prof_y(top_g, x), prof_y(bot_g, x)
    hb = max(2.0, yb - yt)
    s_tail = s if dr < 0 else 1.0 - s
    curl = 0.9 * sin(pi * s_tail ** 2) * (1.0 - s_tail) * min(1.0, hb / 14.0)
    pts.append((x, yt + frac * hb + curl))
    ws.append(min(wmax, 0.24 * hb))
  return taper_ribbon_var(pts, ws)


def belt_sliver_path(b_top, b_bot, frac, xc, ln, wmax, dr, n=26):
  top_g = BAND_PROF[b_top][2]
  bot_g = BAND_PROF[b_bot][1]
  pts, ws = [], []
  for k in range(n + 1):
    s = k / n
    x = xc - 0.5 * ln + ln * s
    yt, yb = prof_y(top_g, x), prof_y(bot_g, x)
    hb = max(4.0, yb - yt)
    y = yt + frac * hb
    dy_grs = (11.0 if y >= 44.0 else -11.0) * exp(-((x - 66.0) ** 2 / 4600.0 + (y - 44.0) ** 2 / 800.0))
    s_tail = s if dr < 0 else 1.0 - s
    curl = 0.8 * sin(pi * s_tail ** 2) * (1.0 - s_tail) * min(1.0, hb / 18.0)
    pts.append((x, y + dy_grs + curl))
    ws.append(min(wmax, 0.16 * hb))
  return taper_ribbon_var(pts, ws)


def moon(i, x, y, r, a, o, w, f, sc=1):
  if sc <= 0:
    return ''
  u, v, h, j = o
  x += u * (1 - cos(w)) + v * sin(w)
  y += h * (1 - cos(w)) + j * sin(w)
  pts = []
  for k in range(180):
    t = k * pi / 90
    z = 24 + 0.58 * sin(3 * t + i) + 0.32 * cos(5 * t - i) + 0.22 * sin(8 * t + i) + 0.18 * cos(17 * t + i)
    pts.append(f'{z * cos(t):.3f},{z * sin(t) * 0.945:.3f}')
  d = 'M' + ' '.join(pts) + 'Z'
  s = path(d)
  b = ''
  plume = ''
  rot = 6 * sin(w + i)

  if i == 3:  # Io, sulfur calderas + erupting plume
    for pts_cluster in [
        [(-34, -14, 4.2), (-29, -8, 3.1), (-38, -5, 2.7)],
        [(28, -28, 3.9), (34, -22, 2.8), (23, -23, 2.6)],
        [(-25, 36, 4.0), (-20, 44, 3.0), (-30, 42, 2.5)],
        [(26, 20, 3.6), (32, 27, 2.7), (21, 25, 2.5)],
    ]:
      patch = ''.join(spot(la, lo, rr, rot, '#f9e2af') for la, lo, rr in pts_cluster)
      b += f'<g fill-opacity="0.88">{patch}</g>'
    # Pele red ring
    b += spot(-18, -40, 7.0, rot, '#eba0ac')
    b += spot(-18, -40, 5.4, rot, D)
    b += spot(-18, -40, 1.5, rot, '#fab387')
    # Loki Patera
    b += spot(12, 38, 5.0, rot, '#f9e2af')
    b += spot(12, 38, 3.8, rot, D)
    b += spot(12, 38, 1.1, rot, '#f9e2af')
    # Prometheus near right limb
    b += spot(-4, 58, 3.0, rot, '#fab387')
    b += spot(-4, 58, 1.1, rot, '#f9e2af')
    # 5 hotspot dots
    for la, lo, rr, hc in [
        (-42, 12, 1.2, '#fab387'),
        (36, -6, 1.1, '#f38ba8'),
        (8, -54, 1.3, '#fab387'),
        (-34, 48, 0.9, '#f38ba8'),
        (24, 52, 1.0, '#fab387'),
    ]:
      b += spot(la, lo, rr, rot, hc)
    # Limb vent glow (clipped inside Io's contour) + 3-cycle eruptive plume behind Io's limb
    b3 = 3 * w
    cx = 0.45 * sin(2 * w)
    vg = 0.82 + 0.28 * sin(b3 + 0.4)
    b += group(
        'rotate(-38) translate(0 -23)',
        oval(0, 0.45, f'{2.3 * vg:.2f}', f'{0.95 * vg:.2f}', '#fab387', 0.90)
        + oval(0, 0.35, f'{1.15 * vg:.2f}', f'{0.5 * vg:.2f}', '#ffdbc0', 0.98),
    )
    pg = (
        '<radialGradient id="plume_back" gradientUnits="userSpaceOnUse" cx="0" cy="-2.8" r="6.8">'
        '<stop offset="0" stop-color="#983e61" stop-opacity=".42"/>'
        '<stop offset=".65" stop-color="#983e61" stop-opacity=".30"/>'
        '<stop offset="1" stop-color="#983e61" stop-opacity="0"/>'
        '</radialGradient>'
        '<radialGradient id="plume_haze" gradientUnits="userSpaceOnUse" cx="0" cy="-2.6" r="6.6">'
        '<stop offset="0" stop-color="#f9e2af" stop-opacity=".82"/>'
        '<stop offset=".45" stop-color="#fab387" stop-opacity=".54"/>'
        '<stop offset=".82" stop-color="#eba0ac" stop-opacity=".26"/>'
        '<stop offset="1" stop-color="#eba0ac" stop-opacity="0"/>'
        '</radialGradient>'
        '<linearGradient id="plume_jet" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="-7.6">'
        '<stop offset="0" stop-color="#ffdbc0" stop-opacity=".96"/>'
        '<stop offset=".55" stop-color="#fab387" stop-opacity=".70"/>'
        '<stop offset="1" stop-color="#eba0ac" stop-opacity="0"/>'
        '</linearGradient>'
    )
    sx, sy = 0.90 + 0.14 * sin(b3 - 0.6), 0.80 + 0.22 * sin(b3)
    umbrella = (
        path('M-5.8 1.4 C-5.7 -5.2 -3.1 -7.4 0 -7.4 C3.1 -7.4 5.7 -5.2 5.8 1.4 Z', 'url(#plume_back)')
        + path('M-6.0 1.4 C-5.9 -5.5 -3.3 -7.7 0 -7.7 C3.3 -7.7 5.9 -5.5 6.0 1.4 Z', 'url(#plume_haze)')
        + path(
            f'M-1.4 1.4 Q{-0.6 + 0.4 * cx:.2f} -3.0 {-3.0 + cx:.2f} -6.0 '
            f'Q{cx:.2f} -7.3 {3.0 + cx:.2f} -6.0 Q{0.6 + 0.4 * cx:.2f} -3.0 1.4 1.4 Z',
            'url(#plume_jet)',
        )
    )
    waves = ''
    for k in range(3):
      tp = (3 * f / 192 + k / 3) % 1
      wy = -0.6 - 6.8 * tp ** 0.82
      wx = cx * tp
      rw = 1.0 + 3.6 * tp ** 1.15
      rh = 0.65 + 1.05 * tp
      wop = 0.88 * sin(pi * tp) ** 0.85
      waves += path(
          f'M{wx - rw:.2f} {wy + rh * 0.4:.2f} Q{wx:.2f} {wy - rh * 1.15:.2f} {wx + rw:.2f} {wy + rh * 0.4:.2f} '
          f'Q{wx:.2f} {wy - rh * 0.25:.2f} {wx - rw:.2f} {wy + rh * 0.4:.2f} Z',
          '#ffdbc0',
          wop,
      )
    pg += group(f'scale({sx:.3f} {sy:.3f})', umbrella) + waves
    for k in range(8):
      tp = (3 * f / 192 + k / 8) % 1
      uu = 0.60 + 0.40 * ((k * 3) % 8) / 7
      sig = 1 if k % 2 == 0 else -1
      px = sig * (1.0 + 6.4 * uu * tp)
      py = -34.0 * uu * tp * (1 - tp)
      pr = 0.82 * (1 - 0.50 * tp)
      pop = 0.95 * sin(pi * tp) ** 0.7
      scol = ('#ffdbc0', '#fab387', '#f9e2af', '#f38ba8')[k % 4]
      pg += f'<circle cx="{px:.2f}" cy="{py:.2f}" r="{pr:.2f}" fill="{scol}" fill-opacity="{pop:.2f}"/>'
    plume = group('rotate(-38) translate(0 -22.2)', pg)

  elif i == 2:  # Europa, double ridges, cycloid, chaos, Pwyll
    for p0, p1 in [((-60, -80), (55, 75)), ((35, -95), (-25, 95)), ((70, 15), (-55, -35)), ((-5, -90), (40, 60))]:
      b += sphline([p0, p1], rot, '#f2cdcd', 1.9, 0.9)
      b += sphline([p0, p1], rot, D, 0.6, 1.0)
    for p0, p1 in [((-45, 5), (50, -65)), ((15, -80), (-65, 35)), ((-20, -75), (65, 25))]:
      b += sphline([p0, p1], rot, '#89dceb', 0.85)
    cyc = [(-45 + 4.5 * abs(sin(4 * pi * k / 79)), -70 + 120 * k / 79) for k in range(80)]
    b += sphline(cyc, rot, '#89dceb', 0.9, sub=1)
    # Conamara Chaos
    b += spot(-8, 42, 4.6, rot, '#eba0ac', 0.48)
    for la, lo, rr in [(-11, 38, 1.2), (-5, 45, 1.3), (-9, 47, 1.0), (-4, 39, 0.9), (-13, 44, 1.1)]:
      b += spot(la, lo, rr, rot, '#cdd6f4', 0.92)
    # Pwyll ray crater
    b += ray_crater(-23, -25, 1.5, rot, '#f5e0dc', '#f5e0dc', 6, 202, 8, 12, 0.78)

  elif i == 8:  # Ganymede, cross-cutting grooved sulci, polar cap, Osiris
    reg1 = [(-22, -88), (-16, -28), (-20, 26), (-14, 88), (-42, 88), (-48, 22), (-40, -32), (-46, -88)]
    reg2 = [(46, -86), (54, -46), (26, 4), (10, -14), (22, -74)]
    for j, (reg, ang_deg) in enumerate([(reg1, 8), (reg2, -48)]):
      rd = sphpoly(reg, rot, '#6c7086')
      cid = f'g{i}r{j}'
      b += f'<clipPath id="{cid}"><path d="{rd}"/></clipPath>'
      b += path(rd, '#6c7086')
      lines = ''
      ca, sa = cos(radians(ang_deg)), sin(radians(ang_deg))
      for m in range(-7, 8):
        off = m * 1.65
        clat, clon = (-30, 0) if j == 0 else (30, -38)
        p0 = (clat + off * ca - 55 * sa, clon - off * sa - 55 * ca)
        p1 = (clat + off * ca + 55 * sa, clon - off * sa + 55 * ca)
        lines += sphline([p0, p1], rot, '#b4befe', 0.6, 0.85, sub=16)
      b += f'<g clip-path="url(#{cid})">{lines}</g>'
    # North polar frost cap
    cap = smallcircle(90, 0, 36, 72)
    cap_pts = []
    for lat, lon in cap:
      px, py, pz = proj(lat, lon, rot)
      if pz >= -0.02:
        cap_pts.append((24 * px, 24 * py))
    if cap_pts:
      cap_pts.sort(key=lambda pt: pt[0])
      cap_d = 'M-26,-26 L' + ' L'.join(f'{px:.2f},{py:.2f}' for px, py in cap_pts) + ' L26,-26 Z'
      b += path(cap_d, '#cdd6f4', 0.42)
    # Osiris bright ray crater
    b += ray_crater(-20, 30, 1.8, rot, '#f5e0dc', '#cdd6f4', 8, 808, 8, 14, 0.8)
    # 4 small dark-floored craters
    for la, lo, rr in [(34, 42, 1.8), (-46, -12, 1.6), (12, 56, 1.5), (-32, -52, 1.7)]:
      b += spot(la, lo, rr, rot, '#b4befe', 0.85) + spot(la, lo, rr * 0.65, rot, D)

  elif i == 10:  # Callisto, Valhalla & Asgard multi-ring basins + saturated craters
    # Valhalla
    b += spot(15, -35, 5.0, rot, '#f2d5cf', 0.9)
    for ang, op in [(14, 0.9), (20, 0.75), (27, 0.6), (35, 0.45)]:
      b += sphline(smallcircle(15, -35, ang, 72), rot, '#baa0ae', 0.75, op, 'stroke-dasharray="7 1.6 3 1.2"', sub=1)
    # Asgard
    b += spot(32, 60, 2.5, rot, '#f2d5cf', 0.9)
    for ang, op in [(8, 0.85), (12, 0.65)]:
      b += sphline(smallcircle(32, 60, ang, 56), rot, '#baa0ae', 0.65, op, 'stroke-dasharray="5 1.4 2.5 1"', sub=1)
    # ~38 craters using deterministic Random(10)
    rng = random.Random(10)
    placed = 0
    tries = 0
    while placed < 38 and tries < 500:
      tries += 1
      la = rng.uniform(-76, 76)
      lo = rng.uniform(-78, 78)
      if in_eye_zone(la, lo) or hypot(la - 15, lo + 35) < 11 or hypot(la - 32, lo - 60) < 7:
        continue
      u = rng.random()
      R = 0.6 + 2.6 * u ** 3
      b += spot(la, lo, R, rot, '#f2d5cf', 0.85)
      b += spot(la, lo, R * 0.72, rot, D, 1.0, 0.18 * R, -0.18 * R)
      if R > 2.0:
        b += spot(la, lo, 0.22 * R, rot, '#f2d5cf')
      placed += 1

  if b:
    rim_g = (
        f'<linearGradient id="rim{i}" gradientUnits="userSpaceOnUse" '
        f'x1="-17" y1="17" x2="17" y2="-17" gradientTransform="rotate({-a})">'
        f'<stop offset="0" stop-color="#f5c2e7" stop-opacity="0"/>'
        f'<stop offset=".55" stop-color="#f5c2e7" stop-opacity="0"/>'
        f'<stop offset="1" stop-color="#f5c2e7" stop-opacity=".9"/>'
        f'</linearGradient>'
    )
    lighting = (
        group(f'rotate({-a})', f'<rect x="-26" y="-26" width="52" height="52" fill="url(#shade)"/>')
        + strokes(d, f'url(#rim{i})', 2.4)
    )
    s += rim_g + f'<clipPath id="m{i}"><path d="{d}"/></clipPath><g clip-path="url(#m{i})">{b}{lighting}</g>'

  if plume:
    s = plume + s

  if i in (2, 3, 8, 10):
    bc = {2: 38, 3: 100, 8: 162, 10: 108}[i]
    df = f - bc
    if -4 < df < 0:
      blink = 0.5 * (1 - cos(pi * (df + 4) / 4))
    elif 0 <= df <= 1:
      blink = 1.0
    elif 1 < df < 7:
      blink = 0.5 * (1 + cos(pi * (df - 1) / 6))
    else:
      blink = 0.0
    iris_col, iris_op, rx_base, ry_base, tilt_deg, asym_r, asym_y = {
        3: ('#fab387', 0.45, 5.7, 6.1, -2.0, 0.20, 0.25),
        2: ('#89dceb', 0.52, 5.8, 6.2, 2.5, -0.15, 0.20),
        8: ('#b4befe', 0.48, 5.6, 6.0, -1.5, 0.25, -0.15),
        10: ('#f2d5cf', 0.42, 5.5, 5.9, 1.8, -0.20, 0.15),
    }[i]
    gx = (1.35 if x < 960 else -1.35) + 0.55 * sin(w + i * 1.7)
    gy = 0.75 + 0.30 * cos(2 * w + i)
    la = radians(-(a + tilt_deg))
    cx1 = 0.85 * cos(la) + 0.85 * sin(la)
    cy1 = 0.85 * sin(la) - 0.85 * cos(la)
    c_r = 0.95 if i == 2 else 0.88
    halos = ''
    eyes = ''
    for k, sign in enumerate((-1, 1)):
      X = sign * 6.05
      Y = -0.8 + (asym_y if sign > 0 else -asym_y)
      erx = rx_base + (asym_r if sign > 0 else -asym_r)
      ery = ry_base + (asym_r * 0.8 if sign > 0 else -asym_r * 0.8)
      halos += oval(f'{X:.2f}', f'{Y:.2f}', f'{erx + 1.35:.2f}', f'{ery + 1.35:.2f}', D)
      if blink >= 0.88:
        eyes += strokes(
            f'M{X - erx * 0.65:.2f} {Y + 1.2:.2f} Q{X:.2f} {Y + 2.3:.2f} {X + erx * 0.65:.2f} {Y + 1.2:.2f}',
            '#cba6f7',
            0.60,
            0.42,
        )
      else:
        cid = f'e{i}_{k}'
        eyes += f'<clipPath id="{cid}"><ellipse cx="{X:.2f}" cy="{Y:.2f}" rx="{erx:.2f}" ry="{ery:.2f}"/></clipPath>'
        inner = group(
            f'translate({X:.2f} {Y:.2f}) rotate({-(a + tilt_deg)}) translate({-X:.2f} {-Y:.2f})',
            oval(f'{X:.2f}', f'{Y:.2f}', f'{erx + 0.2:.2f}', f'{ery + 0.2:.2f}', 'url(#eye_gal)'),
        )
        inner += oval(f'{X:.2f}', f'{Y - ery * 0.82:.2f}', f'{erx * 1.15:.2f}', f'{ery * 0.42:.2f}', D, 0.14)
        px, py, pr = X - sign * 0.45 + gx, Y + gy, 2.45
        inner += oval(f'{px - 0.12:.2f}', f'{py + 0.12:.2f}', f'{pr + 0.55:.2f}', f'{pr + 0.55:.2f}', iris_col, iris_op)
        inner += oval(f'{px:.2f}', f'{py:.2f}', f'{pr:.2f}', f'{pr * 1.04:.2f}', D)
        inner += oval(f'{px + cx1:.2f}', f'{py + cy1:.2f}', f'{c_r:.2f}', f'{c_r:.2f}', '#ffffff', 0.94)
        inner += oval(f'{px - cx1 * 0.65:.2f}', f'{py - cy1 * 0.65:.2f}', '0.36', '0.36', '#f5e0dc', 0.55)
        if blink > 0.005:
          lid_y = (Y - ery - 1.5) + blink * (2 * ery + 2.2)
          inner += path(
              f'M{X - erx - 2:.2f} {Y - ery - 4:.2f} H{X + erx + 2:.2f} V{lid_y:.2f} '
              f'Q{X:.2f} {lid_y + 1.3 * (1 - 0.5 * blink):.2f} {X - erx - 2:.2f} {lid_y:.2f} Z',
              D,
          )
          if blink > 0.3:
            bot_y = (Y + ery + 1.5) - blink * (0.35 * ery + 1.2)
            inner += path(
                f'M{X - erx - 2:.2f} {Y + ery + 4:.2f} H{X + erx + 2:.2f} V{bot_y:.2f} '
                f'Q{X:.2f} {bot_y - 0.9:.2f} {X - erx - 2:.2f} {bot_y:.2f} Z',
                D,
            )
        eyes += f'<g clip-path="url(#{cid})">{inner}</g>'
    s += group(f'rotate({tilt_deg} 0 -0.8)', halos + eyes)
  else:
    for sign in [-1, 1]:
      X = sign * 6.45
      Y = -1
      s += oval(X, Y, 6.3, 7.55, 'url(#eye)') + oval(X - sign * 1.7 + (1 if x < 960 else -1) * 1.25, Y + 1.25, 2.75, 2.95)
  sc_s = r / 24 if sc == 1 else f'{r / 24 * sc:.4f}'
  return group(f'translate({x} {y}) rotate({a}) scale({sc_s})', s)


moons = [
    (748, 379, 8, -15, (-2.1, 0.5, 5.8, 0.4)),
    (733, 409, 11, 9, (-1.4, 1.3, 4.8, -1.8)),
    (748, 444, 18, 5, (-1.7, -0.9, 3.3, 2.9)),
    (729, 493, 24, -7, (-2.1, -1, 4.7, 4.5)),
    (782, 477, 17, -12, (0.2, -2, -1.7, 4.6)),
    (764, 536, 14, 10, (-1.2, 1.1, 4.7, -2.1)),
    (1161, 343, 10, -8, (1.5, 1.6, 4.4, -4.4)),
    (1180, 382, 12, 12, (-1.2, 1.6, 5.6, 2.4)),
    (1154, 417, 27, -14, (-1.2, 1.6, 5.5, 2.4)),
    (1194, 403, 13, -6, (2, 0.5, 0.2, 5.7)),
    (1177, 596, 24, 11, (0.2, 1.9, -4, 1.6)),
    (1215, 586, 14, -9, (0.2, 1.9, -4, 1.7)),
    (1155, 551, 9, -6, (-2.1, 1.2, -6.9, 1.6)),
]


def collar_pt(cx, cy, rx, ry, g_w, g_e, t):
  t %= tau
  kk = 1 + g_w * exp(-((t - pi) / 0.32) ** 2) + g_e * exp(-(min(t, tau - t) / 0.3) ** 2)
  return cx + rx * kk * cos(t), cy + ry * sin(t) * (1 - 0.25 * (kk - 1))


def collar_path(cx, cy, rx, ry, g_w, g_e):
  pts = [collar_pt(cx, cy, rx, ry, g_w, g_e, tau * k / 180) for k in range(180)]
  return 'M' + ' '.join(f'{px:.2f},{py:.2f}' for px, py in pts) + 'Z'


def collar_sliver(cx, cy, rx, ry, g_w, g_e, t0, span, wmax, n=28):
  ts = [(t0 + span * k / n) % tau for k in range(n + 1)]
  pts = [collar_pt(cx, cy, rx, ry, g_w, g_e, t) for t in ts]
  L, R = [], []
  for k, t in enumerate(ts):
    p0, p1 = pts[max(0, k - 1)], pts[min(n, k + 1)]
    tx, ty = p1[0] - p0[0], p1[1] - p0[1]
    ln = hypot(tx, ty) or 1.0
    nx, ny = -ty / ln, tx / ln
    mask = 1.0 - 0.82 * exp(-(abs(t - pi) / 0.42) ** 2)
    hw = 0.5 * wmax * (max(0.0, sin(pi * k / n)) ** 1.35) * mask
    L.append((pts[k][0] + nx * hw, pts[k][1] + ny * hw))
    R.append((pts[k][0] - nx * hw, pts[k][1] - ny * hw))
  return 'M' + ' '.join(f'{x:.2f},{y:.2f}' for x, y in L + R[::-1]) + 'Z'


def scene(f, anim=None):
  f %= 192
  w = tau * f / 192
  s = '<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 1920 1080">'
  s += grad('sky', '#B795FC', '#F7C1E6', 'gradientUnits="userSpaceOnUse" x1="650" y1="850" x2="1270" y2="230"')
  s += grad('eye', '#cba6f7', '#f5c2e7')
  s += (
      '<radialGradient id="eye_gal" cx=".66" cy=".30" r=".78">'
      '<stop offset="0" stop-color="#f8e5f1"/>'
      '<stop offset=".45" stop-color="#e6c1f2"/>'
      '<stop offset=".82" stop-color="#c29cf0"/>'
      '<stop offset="1" stop-color="#a17ee0"/>'
      '</radialGradient>'
  )
  s += (
      f'<radialGradient id="shade" cx=".68" cy=".32" r=".78">'
      f'<stop offset=".42" stop-color="{D}" stop-opacity="0"/>'
      f'<stop offset="1" stop-color="{D}" stop-opacity=".82"/>'
      f'</radialGradient>'
  )
  s += (
      '<radialGradient id="stormg" cx=".5" cy=".5" r=".55">'
      '<stop offset="0" stop-color="#fab387"/>'
      '<stop offset=".6" stop-color="#f2a6a0"/>'
      '<stop offset="1" stop-color="#e78a9b"/>'
      '</radialGradient>'
  )
  s += f'<rect width="1920" height="1080" fill="{D}"/>'
  if anim is not None:
    if anim['disc'] <= 0:
      return (s + '</svg>').encode()
    s += f'<g transform="translate(960 540) scale({anim["disc"]:.4f}) translate(-960 -540)">'
  s += '<clipPath id="disc"><circle cx="960" cy="540" r="308"/></clipPath><g clip-path="url(#disc)"><rect width="1920" height="1080" fill="url(#sky)"/>'
  s += grad('cut', '#B795FC', '#F7C1E6', 'gradientUnits="userSpaceOnUse" x1="-362" y1="44" x2="345" y2="-477"')
  C = 'url(#cut)'
  p = '<clipPath id="ball"><circle r="222"/></clipPath><g clip-path="url(#ball)">' + oval(0, 0, 225, 225)
  band_xcs = {}
  band_sliver_items = []
  for b_idx, frac, cnt, dr, ln, wmax, push in BAND_LANES:
    for k in range(cnt):
      xc = -260.0 + 520.0 * ((k / cnt + dr * (f / 192.0) / cnt) % 1.0)
      band_xcs.setdefault(b_idx, []).append((xc, ln, push, dr))
      band_sliver_items.append((b_idx, frac, xc, ln, wmax, dr))

  belt_xcs = {}
  belt_sliver_items = []
  for b_top, b_bot, frac, cnt, dr, ln, wmax, tug in BELT_LANES:
    for k in range(cnt):
      xc = -260.0 + 520.0 * ((k / cnt + dr * (f / 192.0) / cnt) % 1.0)
      belt_xcs.setdefault(b_top, []).append((xc, ln, tug, dr, 1.0))
      belt_xcs.setdefault(b_bot, []).append((xc, ln, tug, dr, -1.0))
      belt_sliver_items.append((b_top, b_bot, frac, xc, ln, wmax, dr))

  warped_bands = [
      warp_band_coupled(b_idx, w, dr, amp, wl, ph, band_xcs, belt_xcs)
      for b_idx, (dr, amp, wl, ph) in enumerate(BAND_AMB)
  ]
  for wb in warped_bands:
    p += path(wb, C)

  # Negative-space #181826 shear slivers conforming to & swelling inside their lavender bands
  p += '<clipPath id="bands">' + ''.join(f'<path d="{wb}"/>' for wb in warped_bands) + '</clipPath>'
  band_slivers = ''.join(path(band_sliver_path(*it), D) for it in band_sliver_items)
  p += f'<g clip-path="url(#bands)">{band_slivers}</g>'

  # Tapered lavender wind-slivers conforming to their dark belts & tugging adjacent edges
  for it in belt_sliver_items:
    p += path(belt_sliver_path(*it), C)

  for k, (X, Y, R) in enumerate([(-128, -52, 10), (-105, -53, 4), (88, -48, 14), (-51, 58, 11), (-24, 57, 5), (156, 44, 6), (-62, -131, 7)]):
    p += oval(f'{X + 3.5 * sin(w + k * 1.1):.2f}', Y, f'{R * (1 + 0.05 * sin(2 * w + k)):.2f}', f'{R * 0.32:.2f}', C)

  # Wake festoons (west of GRS, rippling in dark belt)
  for k, (fx, fy, sc, ph) in enumerate([(-20, 50, 0.95, 15), (-37, 51, 1.05, 15), (-69, 49, 0.95, 35)]):
    fd = path(fluid_arm(8.5, 2.0, 250, 2.4, ph, w, r_amp=0.6, r_freq=1.5, r_spd=1, w_amp=0.25, w_freq=2.0, w_spd=2, ph_w=k * 2.1, n=48, pw=0.65), C)
    p += group(f'translate({fx + 2 * sin(w + k):.2f} {fy}) scale({sc} {sc * 0.52:.3f}) rotate({15 * sin(w + k):.2f})', fd)

  # Great Red Spot vortex (clean flat-cutout liquid swirl)
  storm_sc = 1 if anim is None else anim['storm']
  if storm_sc > 0:
    spin = 0 if anim is None else anim['spin']
    ring_d = collar_path(66, 44, 54, 29, 0.34, 0.06)
    st = path(collar_path(66, 44, 60, 34, 0.44, 0.12), D)
    st += path(ring_d, C)
    for k, (ex, ey, erx, ery) in enumerate([(11, 42.5, 3.2, 1.4), (4, 44.8, 2.5, 1.1), (-1.5, 43.4, 1.9, 0.9)]):
      st += group(f'translate({ex + 1.5 * sin(w + k):.2f} {ey}) rotate({20 * sin(w + k):.2f})', oval(0, 0, erx, ery, D))

    ef = 'translate(66 44) scale(1 .5)'
    cres_ts = [tau * (k / 3.0 - (f / 192.0) / 3.0) for k in range(3)]
    cres_angles = [(t0 + 0.31) % tau for t0 in cres_ts]
    bd = fluid_blob(46, [(1.35, 4, 0.4, 1), (0.95, 6, 1.7, 2), (0.55, 10, 2.9, -1)], w, extra_ang=spin * 0.5, cres_angles=cres_angles)
    th_str = -90 * f / 192 + spin * 0.5
    cf_str = f'translate(66 44) scale(1 .5) rotate({th_str:.2f})'
    st += f'<clipPath id="grsring"><path d="{ring_d}"/></clipPath>'
    st += f'<clipPath id="grs"><path transform="{ef}" d="{bd}"/></clipPath>'
    st += (
        '<radialGradient id="grsshade" gradientUnits="userSpaceOnUse" cx="86" cy="30" r="64">'
        '<stop offset=".35" stop-color="#983e61" stop-opacity="0"/>'
        '<stop offset="1" stop-color="#983e61" stop-opacity=".6"/>'
        '</radialGradient>'
    )
    st += (
        '<linearGradient id="grsrim" gradientUnits="userSpaceOnUse" x1="40" y1="66" x2="94" y2="22">'
        '<stop offset="0" stop-color="#ffdbc0" stop-opacity="0"/>'
        '<stop offset=".55" stop-color="#ffdbc0" stop-opacity="0"/>'
        '<stop offset="1" stop-color="#ffdbc0" stop-opacity=".95"/>'
        '</linearGradient>'
    )

    # Three razor-tapered dark crescent slivers + interlocking peach out-streamers
    ring_slivers = ''.join(
        path(collar_sliver(66, 44, 51.6, 27.1, 0.25, 0.05, t0, 0.62, 1.75), D)
        for t0 in cres_ts
    )
    out_str = group(
        cf_str,
        ''.join(
            path(fluid_arm(40, 54.5, 76, 4.4, ph, w, r_amp=1.0, r_freq=1.5, r_spd=2, w_amp=0.22, w_freq=2.0, w_spd=2, ph_w=ph * 0.02), '#eba0ac', 0.90)
            for ph in (0, 90, 180, 270)
        ),
    )
    st += f'<g clip-path="url(#grsring)">{ring_slivers}{out_str}</g>'

    # Storm body
    st += f'<path transform="{ef}" d="{bd}" fill="url(#stormg)"/>'

    # Sculptural slow-flowing spiral ribbons + 4 inward-gliding Shepard wisps
    arms_svg = ''
    layers = [
        ([0, 120, 240], 44, 18, 225, 5.8, '#983e61', 0.45, -120 * f / 192, 0.50, 1.2, 2.0, 2, 0.25, 2.0, 2),
        ([20, 140, 260], 38, 8.5, 270, 6.6, '#983e61', 1.00, -120 * f / 192, 0.67, 1.0, 2.5, 2, 0.26, 2.0, 2),
        ([80, 200, 320], 33, 11.5, 220, 2.9, '#ffdbc0', 0.92, -120 * f / 192, 0.67, 0.85, 2.5, 3, 0.35, 2.0, 3),
        ([0, 180], 18.5, 2.4, 320, 4.8, '#983e61', 1.00, -180 * f / 192, 1.00, 0.5, 2.0, 2, 0.22, 2.0, 2),
    ]
    for phases, r0, r1, sweep, wmax, col, op, theta, mult, ra, rf, rs, wa, wf, ws in layers:
      layer_paths = ''.join(
          path(fluid_arm(r0, r1, sweep, wmax, ph, w, ra, rf, rs, wa, wf, ws, ph * 0.03), col, op)
          for ph in phases
      )
      arms_svg += group(f'translate(66 44) scale(1 .5) rotate({theta + spin * mult:.2f})', layer_paths)
    wisps = ''
    for k in range(4):
      tp = (f / 192 + k / 4) % 1
      ra = 42.0 * (9.5 / 42.0) ** tp
      rb = max(4.8, ra * 0.64)
      ph = k * 90.0 - 200.0 * tp + spin * 0.6
      wop = (0.58 if k % 2 == 0 else 0.40) * sin(pi * tp) ** 1.25
      wcol = '#ffdbc0' if k % 2 == 0 else '#983e61'
      wisps += path(fluid_arm(ra, rb, 78, 2.5 * (1 - 0.3 * tp), ph, w, r_amp=0.55, r_freq=1.5, r_spd=2, n=36), wcol, wop)
    arms_svg += group(ef, wisps)
    st += f'<g clip-path="url(#grs)">{arms_svg}<rect x="10" y="10" width="112" height="68" fill="url(#grsshade)"/></g>'

    # Lavender in-streamers biting into storm edge + rim highlight + breathing core
    in_str = group(
        cf_str,
        ''.join(
            path(fluid_arm(55.5, 38.5, 76, 4.1, ph, w, r_amp=0.95, r_freq=1.5, r_spd=2, w_amp=0.22, w_freq=2.0, w_spd=2, ph_w=ph * 0.02), '#d0a6f3')
            for ph in (45, 135, 225, 315)
        ),
    )
    st += f'<g clip-path="url(#grsring)">{in_str}</g>'
    st += f'<path transform="{ef}" d="{bd}" fill="none" stroke="url(#grsrim)" stroke-width="3" clip-path="url(#grs)"/>'
    st += oval(66, 44, f'{3.6 + 0.35 * sin(2 * w):.2f}', f'{1.8 + 0.18 * cos(2 * w):.2f}', '#f9e2af', 0.85)
    st += oval(66, 44, 1.65, 0.82, '#ffdbc0')

    st_tr = f'translate({1.0 * sin(w):.3f} 0) translate(66 44) rotate(33.7) scale(.934 1) rotate(-33.7) translate(-66 -44)'
    if anim is not None:
      st_tr += f' translate(66 44) scale({storm_sc:.4f}) translate(-66 -44)'
    p += group(st_tr, st)

  pt = 'translate(960 743) rotate(-9)' if anim is None else f'translate(960 {743 + anim["dy"]:.2f}) rotate(-9)'
  s += group(pt, p + '</g>') + '</g>'
  s += f'<circle cx="960" cy="540" r="309" stroke="{D}" stroke-width="4" fill="none"/>'
  for i, m in enumerate(moons):
    s += moon(i, *m, w, f, 1 if anim is None else anim['sprites'][i])
  for i, (x, y, r) in enumerate([(705, 459, 5), (807, 397, 3), (1126, 365, 4), (1227, 487, 5), (1197, 642, 3)]):
    if anim is None:
      s += group(f'translate({x} {y}) scale({r * (.88 + .12 * cos(w + 2 * i))})', path('M0 -1.3 Q.1 -.1 1 0 Q.1 .1 0 1.3 Q-.1 .1 -1 0 Q-.1 -.1 0 -1.3'))
    else:
      ss = anim['stars'][i]
      if ss > 0:
        s += group(f'translate({x} {y}) scale({r * (.88 + .12 * cos(w + 2 * i)) * ss:.4f})', path('M0 -1.3 Q.1 -.1 1 0 Q.1 .1 0 1.3 Q-.1 .1 -1 0 Q-.1 -.1 0 -1.3'))
  if anim is not None:
    s += '</g>'
  return (s + '</svg>').encode()


if __name__ == '__main__':
  os.chdir(Path(__file__).parent)
  assert scene(0) == scene(192)
  Path('planet.svg').write_bytes(scene(0))
  if 'build' in sys.argv:
    def render(i):
      return sp.check_output(['rsvg-convert'], input=scene(i))
    with cf.ThreadPoolExecutor(6) as pool, sp.Popen(
        'ffmpeg -loglevel error -y -framerate 24 -f image2pipe -c:v png -i - '
        '-vf scale=out_color_matrix=smpte170m:out_range=tv,format=yuv420p '
        '-c:v libx264 -threads 10 -preset veryfast -crf 12 -profile:v high -level:v 6.0 '
        '-g 240 -bf 0 -sc_threshold 0 -colorspace smpte170m -color_primaries smpte170m '
        '-color_trc smpte170m -color_range tv '
        '-x264-params colorprim=smpte170m:transfer=smpte170m:colormatrix=smpte170m '
        '-movflags +faststart+write_colr 5-jupiter.mp4'.split(),
        stdin=sp.PIPE,
    ) as enc:
      for frame in pool.map(render, range(192)):
        enc.stdin.write(frame)
    assert enc.returncode == 0
    sp.check_call('ffmpeg -loglevel error -y -i 5-jupiter.mp4 -frames:v 1 -pix_fmt bgra -lossless 1 5-jupiter.webp'.split())
