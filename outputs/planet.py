from math import *
import subprocess as sp, concurrent.futures as cf, sys, os
from pathlib import Path

D = '#181826'
FPS = 24
FAST_FRAMES = 8 * FPS    # Moons, stars and Great Red Spot
LOOP_FRAMES = 16 * FPS   # One atmospheric cycle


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


# A surface ribbon is parameterized by arc length u along a parallel, and
# signed distance v across it. Every point, including the return strokes,
# is carried by the same map. A fold always stays part of its own belt.
RADIUS = 222
# latitude height, half width, arc travelled per loop, phase, brush amplitude
BELTS = [
    (-182, 2.0, 106, 2.0, .39),
    (-156, 5.4, 144, 4.6, .73),
    (-119, 9.0, 186, 1.8, 1.0),
    ( -79, 5.6, 147, 2.35, .87),
    ( -36, 12.3, 211, 5.2, 1.0),
    (   2, 2.8, 168, 1.6, .55),
    (  28, 8.0, 151, 3.5, .85),
    (  73, 6.8, 181, 1.2, .95),
]


def pts_d(pts):
  return 'M' + ' '.join(f'{x:.2f},{y:.2f}' for x, y in pts) + 'Z'


def storm_drift(w):
  return 2.6*sin(w), .55*sin(2*w)


def entrain(x, y, w):
  """Shear the two passing jets in the direction of the storm's outer arms."""
  sx, sy = storm_drift(w)
  cx, cy = 66 + sx, 44 + sy
  dx, dy = (x-cx)/58, (y-cy)/32
  radius = hypot(dx, dy)
  if radius > 2.4:
    return x, y
  angle = atan2(dy, dx)
  influence = exp(-5.1*(radius-1.02)**2)
  crest = 4*angle + w - 1.11
  # Drag is strongest at the rim. Passing ripples briefly draw a
  # tongue of cloud inward, then releases it back into the zonal flow.
  angle -= influence*(.23 + .064*sin(crest))
  radius -= influence*(.025 + .077*cos(crest-.6) + .038*sin(7*angle + 2*w))
  return cx + 58*radius*cos(angle), cy + 32*radius*sin(angle)


def current(i, w, color, storm_phase):
  height, half, travel, ph, amplitude = BELTS[i]
  rho = sqrt(RADIUS**2 - height**2)
  limb = pi * rho / 2
  # One spacing per loop. Change depth and reach along the jet so successive
  # folds emerge, unravel and disappear at different longitudes.
  rolls = []
  accents = []
  span = ceil(limb / travel) + 3
  for side, offset in [(-1, 0), (1, .48)]:
    for k in range(-span, span+1):
      u0 = travel * (k + (w - ph) / tau + offset)
      u0 += .042*travel*sin(.033*u0 + side + ph)
      if abs(u0) > limb + travel:
        continue
      life = .5 + .5*sin(.019*u0 + 1.8*ph + side*1.6 - w)
      bend = .5 + .5*cos(.051*u0 - ph + side - w)
      reach = (.123 + .104*bend) * travel
      depth = (5 + 4*life + 4.3*bend) * amplitude
      strength = (.65 + 6.35*life**1.9) * side * (1 if i in [0, 3, 6, 7] else -1)
      v0 = side*(half + depth*(-.03 + .17*cos(u0*.031 - w + ph)))
      rolls.append((u0, v0, reach, depth, strength))
      accents.append((u0, v0, reach, strength))

      # In the turbulent lanes an occasional smaller, counter-rotating
      # fold peels away from the shoulder of a large breaker.
      if (i, side) in ((2, 1), (4, -1), (6, 1), (3, -1)):
        rolls.append((u0 - reach*.94, v0*.93, .48*reach, .67*depth, -.49*strength))

  def project(u, v, vortices=rolls):
    # Wind the contour around local vortex cores *before* draping the
    # strip over the sphere. The broad root of the curl never detaches.
    for u0, v0, rx, ry, turn in vortices:
      if abs(u-u0) < 2.5*rx:
        a, b = (u-u0)/rx, (v-v0)/ry
        theta = turn * exp(-1.8*(a*a+b*b))
        cs, sn = cos(theta), sin(theta)
        u, v = u0 + rx*(a*cs - b*sn), v0 + ry*(a*sn + b*cs)

    longitude = u/rho
    z = max(0, cos(longitude))
    # Long swells and shorter shear waves run at different speeds.
    q = tau*u/travel - w + ph
    r = .031*u - w + ph*.67
    swell = 3.9*sin(r) + 1.6*sin(.071*u - 2*w - ph)
    swell += 1.18*sin(2*q + .07*v) + .74*sin(.166*u - 4*w + ph + v*.18)
    swell += .37*sin(.29*u - 6*w + .3*v + 2*ph)
    width = 1 + .20*sin(q + .9) + .18*cos(.05*u - w + ph) + .115*sin(3*q - .1*v)
    # Rein in the tightest turns near the horizon and the polar cap.
    y = height + (v*width + amplitude*swell)*(.7 + .3*z) - .087*rho*(1-z)
    # Split and recombine north and south of the anticyclone.
    if i >= 4:
      x = rho*sin(longitude)
      wake = exp(-((x - 63 - storm_drift(storm_phase)[0])/62)**2)
      deflection = (-1, -10, -14, 5)[i-4]
      y += deflection*wake
    x = sqrt(RADIUS**2 - y*y) * sin(longitude)
    if abs(u) > limb:
      x = copysign(sqrt(RADIUS**2 - y*y) + abs(u) - limb, u)
    return entrain(x, y, storm_phase) if i >= 6 and vortices else (x, y)

  steps = ceil((limb + 4)*3)
  edge = [(-limb-4) + (2*limb+8)*j/steps for j in range(steps+1)]
  strip = [project(u, -half) for u in edge]
  strip += [project(u, half) for u in reversed(edge)]
  result = path(pts_d(strip), color)

  if i == 6:
    result += storm_wake(project, half, w, color, storm_phase)
  if i not in (0, 5):
    result += curl_accents(project, accents, ph, half, w)
  if i in (2, 4):
    result += split_jet(project, travel, limb, ph, half, w)
  return result


def storm_wake(project, half, w, color, storm_phase):
  # The southern edge divides into a fishtail upstream of the Red Spot.
  # Root both banks in this belt, then comb them around the storm.
  top, bottom = [], []
  for j in range(241):
    t = j/240
    u = -138 + 218*t
    mix = min(1, t*2.25)
    blend = mix*mix*(3-2*mix)
    x, y = project(u, half*.25, ())
    slip = 2.1*sin(.096*u - 3*w) + .83*sin(.198*u - 5*w)
    y = y*(1-blend) + (48 + slip + 31*exp(-((u-59)/48)**2))*blend
    x = x*(1-blend) + u*blend
    h = (sin(pi*t)**1.3)*(3.25+1.15*cos(.068*u - 2*w) + .64*sin(.24*u - 5*w))
    for edge_pts, edge_y in ((top, y-h), (bottom, y+h)):
      a = (x + 55 - 8*sin(w))/26
      b = (edge_y - 50 - 1.5*cos(w))/10
      angle = (4.5 + .9*sin(w))*exp(-1.95*(a*a+b*b))
      edge_pts.append(entrain(x + 26*(a*(cos(angle)-1) - b*sin(angle)),
                       edge_y + 10*(a*sin(angle) + b*(cos(angle)-1)), storm_phase))
  return path(pts_d(top + bottom[::-1]), color)


def curl_accents(project, accents, ph, half, w):
  # Draw tapered dry-brush channels pulled through the same vortex as the
  # contour. Their tips converge at the edge; the lighter current rejoins.
  result = ''
  for u0, v0, rx, turn in accents:
    side = copysign(1, v0)
    wind = copysign(1, turn)*side
    length = rx*(2.1 + .55*cos(u0*.03 + ph))
    strength = .51 + .49*sin(u0*.021 + 1.2*ph - w)
    outer, inner = [], []
    n = 150
    for j in range(n + 1):
      t = j/n
      taper = sin(t*pi)**1.25
      u = u0 + wind*length*(t-.36)
      v = side*(half - taper*(1.8 + .23*half + .6*cos(t*9 + w)))
      h = taper * (.4 + .12*half + .9*strength)
      outer.append(project(u, v - side*h))
      inner.append(project(u, v + side*h))
    ink, density = ('#ffe6f7', .22 + .34*strength) if side < 0 else ('#62497f', .25 + .48*strength)
    result += path(pts_d(outer + inner[::-1]), ink, density)
  return result


def split_jet(project, travel, limb, ph, half, w):
  # Taper both ends of the narrow cuts in the broadest belts.
  result = ''
  span = ceil(limb / travel) + 3
  for k in range(-span, span+1):
    c = travel*(k + (w - ph)/tau + .24)
    if abs(c) > limb + travel:
      continue
    swoop = .55 + .45*sin(c*.021 + ph)
    width = travel*(.285 + .125*cos(c*.033-w+ph))
    a, b = [], []
    for j in range(181):
      t = j/90 - 1
      u = c + width*t
      v = half*(.18 + .34*sin(3*t+ph-.035*c+w) + .15*sin(7*t+w+ph))
      h = (1-t*t)**2 * half * .14 * (1 + .48*sin(5*t + c*.03-w))
      a.append(project(u, v-h))
      b.append(project(u, v+h))
    result += path(pts_d(a+b[::-1]), D, .13+.55*swoop)
  return result


def atmosphere(w, color, storm_phase):
  bands = ''.join(current(i, w, color, storm_phase) for i in range(len(BELTS)))
  # The evening limb falls off more quickly than the sunlit one.
  return (bands + '<radialGradient id="limb" gradientUnits="userSpaceOnUse" '
          f'cx="0" cy="0" fx="84" fy="-90" r="{RADIUS}">'
          f'<stop offset=".34" stop-color="{D}" stop-opacity="0"/>'
          f'<stop offset=".82" stop-color="{D}" stop-opacity=".10"/>'
          f'<stop offset="1" stop-color="{D}" stop-opacity=".67"/>'
          '</radialGradient>' + oval(0, 0, RADIUS, RADIUS, 'url(#limb)'))


# Small companions are asymmetric stones. Their faces keep the same light
# and lids as the large moons, with different proportions and blink beats.
# contour, mineral tint, blink frame, eye radii, tilt, gaze (local x,y)
COMPANIONS = {
    0: ('M-23 -4 C-22 -14 -12 -21 -4 -21 Q1 -24 9 -21 C19 -17 25 -10 24 3 '
        'C24 15 15 21 7 21 Q3 23 -8 21 C-20 18 -26 8 -23 -4Z',
        '#f5c2e7', 68, 6.1, 7.1, 4, 1.1, 1.6),
    1: ('M-25 0 Q-24 -13 -16 -16 C-10 -21 -3 -22 4 -20 Q15 -21 19 -13 '
        'C26 -10 27 0 24 7 Q22 16 12 18 C0 23 -7 22 -17 16 Q-27 12 -25 0Z',
        '#94e2d5', 22, 5.9, 6.1, -3, -.6, 1.6),
    4: ('M-24 8 Q-27 2 -24 -7 C-21 -16 -11 -22 -4 -21 Q2 -23 10 -20 '
        'C22 -17 26 -6 25 2 C24 8 20 9 21 12 Q16 20 6 20 Q-5 23 -10 20 '
        'C-17 19 -22 15 -24 8Z',
        '#eba0ac', 115, 5.85, 6.65, 2, -1.5, .25),
    5: ('M-21 -9 Q-16 -17 -9 -19 C0 -24 6 -23 15 -19 Q22 -15 22 -8 '
        'C26 -2 23 9 18 14 Q16 21 5 22 C-3 25 -16 20 -18 14 Q-26 5 -21 -9Z',
        '#89b4fa', 148, 5.6, 6.8, -4, 1.55, .35),
    6: ('M-25 1 C-23 -10 -14 -20 -7 -19 Q-4 -22 7 -20 C19 -20 25 -11 25 0 '
        'Q25 11 19 14 C13 21 -5 23 -14 17 Q-25 13 -25 1Z',
        '#f9e2af', 47, 6.25, 5.9, 2, -.5, 1.6),
    7: ('M-22 -1 Q-22 -15 -11 -20 Q-8 -23 -1 -22 C6 -25 16 -20 19 -14 '
        'Q25 -6 22 2 C24 12 14 22 5 22 C-9 26 -21 15 -20 9 Q-24 5 -22 -1Z',
        '#cba6f7', 92, 5.8, 7.25, 4, 1.2, 1.2),
    9: ('M-24 -3 Q-23 -13 -15 -16 C-9 -22 1 -22 12 -18 Q20 -17 23 -8 '
        'C29 2 23 12 16 16 C9 18 9 22 0 21 Q-10 23 -17 16 C-25 12 -27 4 -24 -3Z',
        '#f2cdcd', 56, 5.95, 6.25, 1, -1.45, .15),
    11: ('M-24 -6 C-20 -14 -12 -24 1 -21 C10 -23 17 -18 20 -12 Q27 -6 23 4 '
         'C24 12 16 20 10 20 Q6 23 -2 21 C-11 22 -20 16 -21 11 Q-27 5 -24 -6Z',
         '#89dceb', 172, 6.1, 6.65, -2, -1.4, -.55),
    12: ('M-22 -7 C-16 -17 -12 -20 -4 -20 Q2 -23 10 -20 C20 -18 27 -4 23 4 '
         'Q25 8 18 13 C11 21 4 24 -5 21 Q-13 21 -19 14 C-24 10 -26 0 -22 -7Z',
         '#b4befe', 133, 5.95, 7.0, -2, .85, 1.6),
}


def contour(knots, closed=False, steps=7):
  """Cubic ink contour through unevenly spaced, hand-placed landmarks."""
  pts = []
  controls = ([knots[-1]] + knots + knots[:2] if closed else
              [knots[0]] + knots + [knots[-1]])
  for a, b, c, d in zip(controls, controls[1:], controls[2:], controls[3:]):
    for k in range(steps):
      t = k/steps
      h = t*t*(3-2*t)
      pts.append(tuple(y + h*(z-y) + .44*t*(1-t)*((1-t)*(z-x) - t*(u-y))
                       for x, y, z, u in zip(a, b, c, d)))
  if not closed:
    pts.append(knots[-1])
  return pts


def weather(x, y, scale):
  # A fixed displacement in surface coordinates. Crossing faults, both
  # banks of a groove and the ejecta they cut all bend together.
  return (x + scale*(.32*sin(.8*y + .29*x) + .12*sin(1.7*y - .54*x)),
          y + scale*(.29*sin(.95*x + .18*y) + .13*cos(1.8*x - .7*y)))


class MoonMap:
  """Paint in a face-on reference view, then rotate the surface with the moon."""
  def __init__(self, rot, texture=1):
    self.texture = texture
    self.cs, self.sn = cos(radians(rot)), sin(radians(rot))
    self.ink = []

  def paint(self, pts, color, opacity):
    projected = []
    for x, y in pts:
      x, y = weather(x, y, self.texture)
      z = sqrt(max(0, 24*24 - x*x - y*y))
      # Carry marks to the horizon. The moon's silhouette clips the bleed.
      if z > 0:
        if z*self.cs >= x*self.sn:
          x = x*self.cs + z*self.sn
        else:
          x = copysign(hypot(x, z), x)
      projected.append((x, y))
    self.ink.append(path(pts_d(projected), color, opacity))

  def patch(self, knots, color, opacity=1):
    # Round the banks without ironing out their indentations.
    bank = []
    for (x,y), (u,v) in zip(knots, knots[1:]+knots[:1]):
      bank.extend([(.8*x+.2*u, .8*y+.2*v), (.2*x+.8*u, .2*y+.8*v)])
    self.paint(contour(bank, True, 4), color, opacity)

  def line(self, knots, width, color, opacity=1, offset=0):
    self.trace(contour(knots), width, color, opacity, offset)

  def trace(self, pts, width, color, opacity, offset=0):
    left, right = [], []
    for j, (x, y) in enumerate(pts):
      a, b = pts[max(0, j-1)], pts[min(j+1, len(pts)-1)]
      dx, dy = b[0]-a[0], b[1]-a[1]
      size = hypot(dx, dy) or 1
      t = j/(len(pts)-1)
      h = .5*width*sin(pi*t)**.46 * (1 + .21*sin(13*t+x*.3) + .11*cos(23*t+y))
      for bank, dist in ((left, offset+h), (right, offset-h)):
        bank.append((x-dist*dy/size, y+dist*dx/size))
    self.paint(left+right[::-1], color, opacity)

  def dab(self, x, y, r, color, opacity=1, aspect=1, rough=.12):
    # Compress the radial axis of pits and vents towards the limb.
    a = atan2(y, x)
    foreshorten = sqrt(max(.1, 1-(x*x+y*y)/576))
    pts = []
    for k in range(32):
      t = tau*k/32
      v = r*(1 + rough*(sin(3*t+y) + .57*cos(5*t-x) + .31*sin(8*t+x)))
      u, v = v*cos(t)*foreshorten, v*sin(t)*aspect
      pts.append((x + u*cos(a) - v*sin(a), y + u*sin(a) + v*cos(a)))
    self.paint(pts, color, opacity)

  def pit(self, x, y, r, tint):
    self.dab(x, y, r, tint, .88, rough=.067)
    if r > .83:
      self.dab(x+.11*r, y-.13*r, .73*r, D, .96, rough=.086)
    if r > 1.95:
      self.dab(x, y, .2*r, tint, .87)

  def ejecta(self, x, y, r, color, rays):
    for j, (dx, dy) in enumerate(rays):
      self.line([(x,y), (x+dx*.4+.18*sin(j), y+dy*.42), (x+dx,y+dy)],
                .46 + .21*(j%3), color, .8)
    self.dab(x, y, r, color, .96, rough=.17)
    self.dab(x+.15, y-.15, .46*r, '#fff5e9')


def minor_terrain(i, rot):
  """One mineral tint and a few broad brush marks per small companion."""
  m = MoonMap(rot, .71)
  tint = COMPANIONS[i][1]

  def hollow(x, y, r):
    # Uneven illuminated crescent around a dark, offset floor.
    m.dab(x, y, r, tint, .67, rough=.079)
    m.dab(x+.13*r, y-.18*r, .75*r, D, rough=.059)

  if i == 0:  # Rose: a scooped rim and its little companion
    m.patch([(1,-16),(7,-20),(13,-19),(19,-14),(16,-9),(9,-10)], tint, .19)
    hollow(10,-13,5.1)
    m.line([(2,-15),(4,-11),(8,-9),(12,-9)], 1.36, tint, .73)
    m.dab(16,-7,1.8,tint,.76)
  elif i == 1:  # Mint: a broken ridge above a dark plain
    m.patch([(-24,-5),(-17,-13),(-12,-17),(-2,-22),(5,-19),(2,-13),
             (-5,-12),(-9,-9),(-13,-11),(-18,-7)], tint,.32)
    m.line([(-23,-5),(-17,-9),(-12,-11),(-9,-9),(-5,-13),(3,-15)], 2.07,tint,.66)
    m.line([(-17,-12),(-11,-14),(-9,-12),(-6,-14)], 1.18,tint,.47)
    m.dab(14,10,2.6,tint,.7,1.24,.2)
  elif i == 4:  # Russet: terraced highlands and a large basin
    m.patch([(-17,16),(-12,12),(-6,13),(1,9),(7,9),(12,6),(16,6),
             (21,-3),(25,-6),(23,9),(11,19),(3,20),(-3,17),(-10,18)], tint,.32)
    m.line([(-18,15),(-11,12),(-5,13),(2,10),(6,10),(11,6),(16,5),(21,-4)], 1.85,tint,.69)
    m.line([(-11,16),(-5,16),(1,12),(5,13)], 1.35,tint,.54)
    hollow(-13,-10,5.5)
    m.dab(-5,-14,1.9,tint,.78)
    m.dab(-3,-11,1.1,tint,.58)
    hollow(10,12,3.4)
  elif i == 5:  # Blue: a fan of striae with a vein on the opposite limb
    m.patch([(2,-17),(8,-20),(15,-18),(21,-10),(22,1),(17,-5),
             (11,-7),(9,-11),(6,-11)], tint,.31)
    m.line([(1,-17),(7,-10),(11,-9),(14,-6),(18,-5),(22,0)], 2.05,tint,.74)
    m.line([(5,-20),(10,-14),(10,-12),(16,-10),(20,-5)], 1.55,tint,.71)
    m.line([(-23,1),(-18,5),(-15,5),(-12,11),(-7,14)], 1.68,tint,.66)
    m.dab(-9,12,2.46,tint,.74,1.35,.16)
  elif i == 6:  # Gold: a chip of warm stone with two flecks
    m.patch([(3,15),(10,8),(18,5),(16,10),(13,14),(7,16)], tint,.20)
    m.patch([(7,12),(10,8),(13,7),(15,9),(13,13),(10,14)], tint,.78)
    m.line([(8,10),(11,9),(12,7),(15,8)], 1.17,tint,.84)
    m.dab(4,13,1.65,tint,.67)
    m.dab(17,5,1.48,tint,.85)
  elif i == 7:  # Violet: two overlapping bowls and a high brow
    m.patch([(-20,6),(-14,6),(-9,9),(-3,10),(2,16),(-7,18),(-15,14)], tint,.18)
    hollow(-12,10,5.15)
    hollow(-3,14,3.3)
    m.line([(0,-10),(6,-12),(11,-12),(14,-14),(21,-8)], 2.05,tint,.78)
    m.line([(7,-15),(12,-17),(16,-14)], 1.3,tint,.51)
  elif i == 9:  # Blush: an old split with a lighter fault scarp
    m.patch([(-16,-14),(-9,-21),(-1,-20),(-4,-15),(-2,-12),(-10,-10)], tint,.30)
    m.line([(-15,-18),(-12,-13),(-9,-10),(-5,-11),(0,-10),(6,-12),
            (12,-9),(16,-8),(17,-3),(22,1)], 1.77,tint,.78)
    m.line([(4,-11),(9,-15),(14,-16)], 1.26,tint,.53)
    hollow(11,11,3.94)
  elif i == 11:  # Cyan: scalloped frost cap above a chain of pits
    m.patch([(-21,-16),(-16,-13),(-10,-14),(-6,-11),(0,-10),(3,-8),
             (7,-14),(11,-12),(17,-13),(22,-20),(9,-24),(-16,-23)], tint,.34)
    m.line([(-21,-15),(-13,-14),(-9,-12),(-5,-12),(2,-9),(7,-14),
            (12,-12),(18,-13)], 1.76,tint,.78)
    m.line([(-11,-16),(-6,-15),(-1,-16),(4,-13)], 1.18,tint,.5)
    hollow(14,10,4.1)
    hollow(6,13,2.68)
    m.dab(0,12,1.42,tint,.72)
  elif i == 12:  # Periwinkle: a hooked ledge and a solitary dimple
    m.patch([(-22,-1),(-19,-11),(-14,-14),(-9,-13),(-13,-10),
             (-14,-7),(-17,-6)], tint,.25)
    m.line([(-21,-1),(-18,-7),(-15,-9),(-14,-12),(-9,-13)], 2.32,tint,.73)
    hollow(15,8,4.28)
  return ''.join(m.ink)


def io_map(m):
  # Irregular sulphur plains with peach margins around the dark paterae.
  gold, pale, lava = '#fab387', '#f9e2af', '#f38ba8'
  m.patch([(-21,-12),(-15,-14),(-12,-18),(-9,-17),(-6,-18),(-5,-15),(-7,-11),
           (-6,-8),(-10,-9),(-14,-7),(-17,-10)], gold, .82)
  m.patch([(-18,-12),(-14,-13),(-11,-17),(-8,-16),(-6,-14),(-9,-12),(-8,-9),
           (-11,-10),(-14,-9)], pale)
  m.line([(-21,-7),(-18,-8),(-16,-6),(-14,-7)], 1.4, gold)
  m.dab(-9,-14,1.4,D)
  m.line([(-15,-18),(-13,-16),(-10,-14),(-11,-12),(-8,-10)], 1.55, D)
  m.patch([(-2,-10),(1,-14),(0,-17),(6,-16),(10,-19),(12,-14),(9,-11),
           (7,-9),(4,-11),(2,-9)], pale, .95)
  m.line([(0,-14),(5,-14),(8,-16),(14,-16)], 1.4, gold)
  m.dab(6,-13,1.9,D,1,.73,.25)
  m.dab(6,-13,.84,lava)
  m.line([(-4,-13),(-2,-16),(-4,-19),(2,-20),(5,-18)], 1.05,gold)
  # Pele's broad red ejecta apron and incandescent vent.
  m.patch([(-23,4),(-20,2),(-16,0),(-12,2),(-8,6),(-11,12),
           (-14,15),(-19,13)], '#ea724f',.58)
  m.patch([(-22,5),(-19,2),(-15,1),(-11,3),(-10,7),(-11,11),(-15,14),
           (-19,12),(-20,9)], lava, .95)
  m.patch([(-20,5),(-17,3),(-14,4),(-12,7),(-13,10),(-16,11),(-19,9)], D)
  m.line([(-18,6),(-17,8),(-14,8),(-13,11),(-9,12)], 1.4, gold)
  m.dab(-16,7,1.35,pale)
  # Loki's irregular dark floor and central island.
  m.patch([(10,-10),(14,-13),(18,-11),(19,-7),(18,-4),(19,-1),(15,1),
           (12,-4)], pale)
  m.patch([(12,-7),(15,-11),(17,-9),(16,-6),(18,-3),(15,-2)], D)
  m.dab(15,-6,1.1,gold)
  m.line([(11,-13),(14,-14),(17,-13),(19,-8),(21,-7)],1.1,lava)
  m.patch([(-11,17),(-8,13),(-6,10),(-2,11),(1,9),(4,12),(1,14),(3,17),
           (-3,19),(-6,17)], pale)
  m.patch([(-4,10),(-3,13),(1,14),(4,12),(2,16),(-1,17),(-5,14)], gold)
  m.line([(-11,18),(-6,14),(-3,15),(0,13),(2,14)], 2.1, gold)
  m.patch([(8,12),(13,9),(15,6),(18,6),(20,9),(16,11),(15,15),(12,14)], pale)
  m.line([(11,15),(14,11),(17,10),(18,6)], 1.15, gold)
  m.dab(14,10,1.8,D,1,.74)
  m.line([(2,19),(6,19),(7,16),(11,15),(15,16)],1.6,gold)
  m.dab(20,1,2.2,gold,1,1.35,.20)
  for x,y,r,c in [(-19,-4,1.4,gold),(-3,-17,1,lava),(5,16,1.45,lava),
                  (8,13,.73,pale),(18,-13,1.1,gold),(-6,13,1.4,D),(21,1,.75,pale)]:
    m.dab(x,y,r,c)
  return ''.join(m.ink)


def europa_map(m):
  ice, frost, rust = '#89dceb', '#cdd6f4', '#eba0ac'
  m.patch([(-24,-8),(-13,-15),(-6,-13),(3,-18),(14,-9),(20,3),(7,8),
           (-8,18),(-19,12)], '#89b4fa', .17)
  # Disrupted ice rafts in the darker matrix of Conamara Chaos.
  m.patch([(11,5),(14,1),(18,-2),(21,1),(20,5),(17,10),(13,8)], rust, .52)
  for x, y, r in [(15,3,1.5),(18,1,1.1),(18,5,1.48),(15,7,.9),(20,3,.7)]:
    m.dab(x,y,r,frost,.96,1.25,.23)
  # Hairline cracks fork and meet the broader double ridges.
  for vein in [
      [(-24,-9),(-17,-10),(-13,-13),(-8,-14),(-4,-23)],
      [(-19,17),(-14,10),(-14,6),(-10,2),(-7,-6),(-7,-14),(-10,-24)],
      [(4,-22),(5,-14),(9,-8),(12,-4),(19,-5),(23,-8)],
      [(0,24),(5,14),(9,11),(12,4),(16,-3),(14,-13)],
      [(-17,9),(-10,11),(-6,14),(3,14),(9,18),(15,18)],
  ]:
    m.line(vein, .85, ice, .94)
  for ridge in [
      [(-25,3),(-19,-6),(-15,-9),(-8,-10),(-4,-13),(3,-14),(10,-18),(18,-18)],
      [(-14,-23),(-11,-16),(-6,-11),(-5,-6),(1,3),(3,11),(8,16),(9,23)],
      [(-19,19),(-10,17),(-6,13),(1,10),(7,9),(12,4),(14,-1),(20,-7),(22,-15)],
      [(-23,-7),(-17,1),(-15,8),(-9,13),(-5,20),(-1,24)],
  ]:
    m.line(ridge, 2.32, '#ad685d', .93)
    m.line(ridge, .84, '#f2cdcd', 1, -.67)
    m.line(ridge, .70, '#f5e0dc', .99, .72)
  m.line([(-22,4),(-18,1),(-17,-6),(-11,-15)], .7, ice)
  m.line([(-3,-11),(0,-12),(4,-10),(9,-11),(16,-18)], .74, frost, .8)
  m.line([(5,11),(12,14),(16,11),(21,10)], .86, rust)
  # Joined scallops of a cycloid fracture.
  for a,b,c in [((-20,12),(-16,11),(-12,15)),((-12,15),(-7,14),(-2,18)),
                ((-2,18),(3,16),(8,18)),((8,18),(12,14),(17,14))]:
    m.line([a,b,c],1.22,ice)
  m.ejecta(-10,10,1.5,'#f5e0dc',[(-4,-2),(-5,1),(-2,4),(2,3),(4,1),(0,-3)])
  return ''.join(m.ink)


def ganymede_map(m):
  blue, frost = '#b4befe', '#cdd6f4'
  # Broken frost margin over ancient dark terrain.
  m.patch([(-22,-22),(-14,-16),(-10,-18),(-4,-15),(-2,-17),(3,-16),(6,-19),(14,-15),
           (21,-17),(24,-26),(-22,-26)], frost, .64)
  m.line([(-16,-19),(-12,-18),(-8,-19),(-3,-17),(3,-20),(10,-18)], 1.6, frost)
  m.line([(-18,-15),(-10,-16),(-7,-14),(-3,-14),(1,-17)],.92,blue)
  # Bands of grooved ice. The ridges fan out, truncate
  # one another and leave islands of the older material between them.
  m.patch([(-25,-10),(-15,-16),(-11,-14),(-7,-15),(-4,-12),(7,-7),
           (2,-3),(-7,-4),(-13,-8),(-17,-7)], '#777fae')
  m.patch([(-22,-7),(-15,-6),(-12,-9),(-11,-6),(-14,-4),(-17,0),(-21,-1)], '#575e82', .73)
  m.line([(-24,-3),(-17,-5),(-12,-10),(-9,-15)],1.22,blue)
  for j in range(4):
    m.line([(-21+j*2,-10-j*1.2),(-15+j*2,-11-j),(-10+j*2,-9-j*1.25),
            (-7+j*2,-9-j*.85),(1+j*1.4,-3-j*.9)], 1.15, blue, .92)
  m.patch([(-24,8),(-14,9),(-10,7),(-4,10),(4,8),(11,10),(16,7),(25,6),
           (20,13),(14,14),(9,17),(2,16),(-2,18),(-10,15),(-16,16)], '#717ba6')
  for j in range(4):
    m.line([(-24,9+j),(-13,10+1.5*j),(-6,10.6+j*1.8),(0,11+1.44*j),
            (8,10+1.35*j),(15,11+j*.75),(23,7+j*1.6)], .98+.18*sin(j), blue)
  m.patch([(-9,23),(-3,17),(1,15),(8,7),(10,3),(13,-1),(14,3),(13,8),
           (10,12),(4,16),(2,20),(-5,24)], '#616888')
  m.line([(-19,9),(-13,12),(-9,12),(-3,15),(2,13)],1.35, D,.65)
  for j in range(3):
    m.line([(-9+j*3,24),(-1+2*j,17),(4+j*2,14),(7+j*2,9),(12+j,1+j)], 1.13, blue)
  for x,y,r in [(-17,1,2.1),(-15,5,.8),(11,-12,2.35),(16,-6,1.2),(4,-13,.92),(-9,18,1.6)]:
    m.pit(x,y,r,blue)
  m.ejecta(14,9,1.8,'#f5e0dc',[(-8,-1),(-5,-4),(-2,-6),(1,-8),(3,-4),(6,-3),
                                   (4,2),(0,6),(-3,5),(-5,3)])
  return ''.join(m.ink)


def callisto_map(m):
  chalk, mauve = '#f2d5cf', '#c9a6b6'

  def basin(x, y, core, rings):
    # Nested, incomplete scarps around a bright, worn impact floor.
    tilt = atan2(y,x)
    squash = sqrt(1-(x*x+y*y)/576)
    m.dab(x,y,core*1.55,'#947281',.44,rough=.12)
    m.dab(x,y,core,chalk,.88,rough=.11)
    m.dab(x-.65,y+.46,core*.54,'#f5e0dc')
    for j, radius in enumerate(rings):
      for start, span in [(.18,2.1),(2.52,1.06),(3.86,2.37)]:
        pts = []
        for k in range(38):
          t = start + j*1.37 + span*k/37
          r = radius + .39*sin(4*t+j) + .25*cos(7*t-2*j) + .14*sin(13*t)
          u, v = squash*r*cos(t), r*sin(t)
          pts.append((x+u*cos(tilt)-v*sin(tilt), y+u*sin(tilt)+v*cos(tilt)))
        m.trace(pts, 1.24-.09*j, mauve, .96-.11*j)

  m.patch([(-23,4),(-19,-1),(-14,3),(-11,9),(-6,13),(5,13),(2,18),
           (-6,20),(-13,15),(-19,14)], '#705565', .46)
  m.patch([(8,-19),(11,-14),(15,-8),(22,-6),(21,-1),(15,-5),(9,-9)], '#705565', .45)
  basin(-12.8,-8.7,3.52,[5.35,7.8,10.5,13.8])
  basin(14.6,-11,2.0,[3.75,5.85])
  # A few overlapping bowls amid a scattering of much older small pits.
  for x, y, r in [(-17,6,2.5),(-15,8,1.05),(-11,14,3.25),(-6,16,1.55),
                  (3,13,2.55),(8,17,1.65),(14,7,3.05),(17,4,1.23),
                  (-2,-17,2.45),(4,-13,1.62),(1,-11,1.13),(17,-3,1.8)]:
    m.pit(x,y,r,chalk)
  for j in range(26):
    t = 2.4*j
    r = 16.6 + 4.8*cos(7*j)
    x, y = r*cos(t), r*sin(t)
    if hypot(x+12.5,y+9) < 5 or hypot(x-16,y+12.6) < 3 or (abs(x)<13 and abs(y)<8):
      # Place any obscured specks along the exposed southern limb.
      x, y = 15*sin(j*1.68), 20-6*sin(j*1.68)**2
    m.pit(x,y,.53+.61*sin(j*8)**2,mauve if j%3 else chalk)
  return ''.join(m.ink)


def moon(i, x, y, r, a, o, w, f, sc=1):
  if sc <= 0:
    return ''
  u, v, h, j = o
  x += u * (1 - cos(w)) + v * sin(w)
  y += h * (1 - cos(w)) + j * sin(w)
  companion = COMPANIONS.get(i)
  if companion:
    d, tint, bc, rx_base, ry_base, tilt_deg, gx, gy = companion
    phase = w + i * 1.8
    a += 4.8 * sin(phase) + 1.45 * sin(2 * w - i)
  else:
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

  if companion:
    rot = 10 * sin(phase - .6) + 2 * sin(2 * w + i)
    b = minor_terrain(i, rot)

  elif i == 3:  # Io, sulfur calderas + erupting plume
    b = io_map(MoonMap(rot, .82))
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
      tp = (3 * f / FAST_FRAMES + k / 3) % 1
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
      tp = (3 * f / FAST_FRAMES + k / 8) % 1
      uu = 0.60 + 0.40 * ((k * 3) % 8) / 7
      sig = 1 if k % 2 == 0 else -1
      px = sig * (1.0 + 6.4 * uu * tp)
      py = -34.0 * uu * tp * (1 - tp)
      pr = 0.82 * (1 - 0.50 * tp)
      pop = 0.95 * sin(pi * tp) ** 0.7
      scol = ('#ffdbc0', '#fab387', '#f9e2af', '#f38ba8')[k % 4]
      pg += f'<circle cx="{px:.2f}" cy="{py:.2f}" r="{pr:.2f}" fill="{scol}" fill-opacity="{pop:.2f}"/>'
    plume = group('rotate(-38) translate(0 -22.2)', pg)

  elif i == 2:
    b = europa_map(MoonMap(rot, .66))
  elif i == 8:
    b = ganymede_map(MoonMap(rot, .71))
  elif i == 10:
    b = callisto_map(MoonMap(rot, .45))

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

  if not companion:
    bc = {2: 38, 3: 100, 8: 162, 10: 108}[i]
    iris_col, iris_op, rx_base, ry_base, tilt_deg, asym_r, asym_y = {
        3: ('#fab387', 0.45, 5.7, 6.1, -2.0, 0.20, 0.25),
        2: ('#89dceb', 0.52, 5.8, 6.2, 2.5, -0.15, 0.20),
        8: ('#b4befe', 0.48, 5.6, 6.0, -1.5, 0.25, -0.15),
        10: ('#f2d5cf', 0.42, 5.5, 5.9, 1.8, -0.20, 0.15),
    }[i]
    gx = (1.35 if x < 960 else -1.35) + 0.55 * sin(w + i * 1.7)
    gy = 0.75 + 0.30 * cos(2 * w + i)
  else:
    iris_col, iris_op = tint, .35
    asym_r, asym_y = .27 * cos(i), .37 * sin(i)
    # Brief glances independent of the longer floating motion.
    glance = ((1 + cos(w + 2.37 * i)) / 2) ** 10
    gx += .44 * sin(phase) + (1.9 if gx < 0 else -1.9) * glance
    gy += .33 * cos(2 * w + i) - 1.2 * glance
  df = f - bc
  if -4 < df < 0:
    blink = 0.5 * (1 - cos(pi * (df + 4) / 4))
  elif 0 <= df <= 1:
    blink = 1.0
  elif 1 < df < 7:
    blink = 0.5 * (1 + cos(pi * (df - 1) / 6))
  else:
    blink = 0.0
  la = radians(-(a + tilt_deg))
  cx1 = 0.85 * cos(la) + 0.85 * sin(la)
  cy1 = 0.85 * sin(la) - 0.85 * cos(la)
  c_r = 1.05 if companion else (0.95 if i == 2 else 0.88)
  halos = ''
  eyes = ''
  for k, sign in enumerate((-1, 1)):
    X = sign * (6.32 if companion else 6.05)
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
      px, py, pr = X - sign * 0.45 + gx, Y + gy, 2.75 if companion else 2.45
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


def storm_collar(w, spin, color):
  """A low, elliptical cloud bank, rolled at the two shear interfaces."""
  phase = w - 1.5*radians(spin)
  # The jet junctions stay on the flanks. The passing current winds up
  # one fold while the other stretches back out into the cloud belt.
  crests = [
      (pi + .16*cos(phase), .35, 7.6, 3.1 + 1.5*sin(phase+.6)),
      (-.30 + .20*cos(phase+1.4), .28, 6.3, 2.35 + 1.8*cos(phase-.2)),
  ]

  def point(t, v):
    for center, reach, depth, turn in crests:
      a = ((t-center+pi) % tau - pi)/reach
      b = v/depth
      angle = turn*exp(-1.8*(a*a + b*b))
      cs, sn = cos(angle), sin(angle)
      t += reach*(a*(cs-1) - b*sn)
      v = depth*(a*sn + b*cs)
    west = exp(-((t % tau - pi - .11*sin(w))/.46)**2)
    east = exp(-(((t + pi) % tau - pi + .14*cos(w))/.5)**2)
    r = 56 + v + 1.2*sin(4*t + phase) + .9*cos(7*t + 2*phase) + .45*sin(12*t + 4*phase)
    tail = (11*west + 7*east)*exp(.043*v)
    return 66 + (r+tail)*cos(t), 44 + .54*r*sin(t) - .13*tail*cos(t)

  edge = pts_d([point(tau*j/540, 0) for j in range(540)])
  ink = path(edge, color)
  for center, reach, _, _ in crests:
    for offset, width, tint, opacity, lead in [
        (.8, 1.5, D, 1, .19),
        (-3.6, 2.5, '#62497f', .72, -.12),
        (-7.4, 1.25, '#ffe6f7', .76, .35),
    ]:
      a, b = [], []
      for j in range(121):
        u = j/120
        t = center + reach*(4.6*u-1.7) + lead + .13*sin(phase+center)
        y = offset + 1.25*sin(5*u + 2*center + phase)
        h = width*sin(pi*u)**1.45
        a.append(point(t, y-h))
        b.append(point(t, y+h))
      ink += path(pts_d(a + b[::-1]), tint, opacity)
  return edge, ink


def storm_interior(w, spin):
  """Comb the pigment through the same local folds as the storm boundary."""
  phase = w - radians(spin)
  rolls = []
  # Angle, distance from center, angular reach, depth, signed curl.
  for angle, r, reach, depth, turn in [
      (.28, 32, .43, 9, 3.8), (1.75, 43, .31, 8, -2.85),
      (2.85, 27, .53, 8.5, 3.8), (4.1, 44, .38, 8, 3.55),
      (5.16, 21, .44, 6, -2.1),
  ]:
    center = angle + .30*cos(phase - 1.4*angle)
    rolls.append((center, r + 1.6*sin(phase+angle), reach, depth,
                  turn*(.78 + .30*sin(phase + 2*angle))))

  def point(t, r):
    for center, radius, reach, depth, turn in rolls:
      a = ((t-center+pi) % tau - pi)/reach
      b = (r-radius)/depth
      if a*a + b*b < 8:
        twist = turn*exp(-1.45*(a*a+b*b))
        cs, sn = cos(twist), sin(twist)
        t += reach*(a*(cs-1) - b*sn)
        r = radius + depth*(a*sn + b*cs)
    # Irregular brush edges, diminishing towards the eye.
    r += min(1, (r/28)**1.8)*(1.26*sin(2*t + .11*r + phase)
                       + .85*sin(5*t - .17*r + 2*phase)
                       + .47*cos(9*t + .13*r + 3*phase))
    return r*cos(t), r*sin(t)

  def ribbon(start, sweep, r0, r1, width, tint, alpha, seed):
    left, right = [], []
    n = 160
    for j in range(n+1):
      u = j/n
      t = start + sweep*u
      r = r0 + (r1-r0)*u + .87*sin(7*u + seed + phase)*sin(pi*u)
      h = width*sin(pi*u)**.84*(1 + .24*sin(9*u + seed - phase)
                                 + .16*cos(19*u + 2*seed - 2*phase))
      left.append(point(t, r-h))
      right.append(point(t, r+h))
    return path(pts_d(left + right[::-1]), tint, alpha)

  body = pts_d([point(tau*j/420, 45.5) for j in range(420)])
  ink = ''
  # Long, thin veins in the ochre underpainting.
  for az in (0, pi):
    ink += ribbon(az-.5*phase, 4.8, 45, 19, 1.6, '#ffd4aa', .74, .4)
  # Each stroke sweeps a fraction of a turn before tapering back into
  # the pigment. Stagger their lifetimes so they never form a rigid rotor.
  for launch, age0, sweep, r0, r1, width, tint, alpha, rate in [
      (.4, .28, 4.1, 47, 26, 3.65, '#a04465', .74, .25),
      (3.3, .63, 3.5, 45, 20, 5.1, '#b44869', .8, .25),
      (5.0, .93, 2.9, 44, 28, 3.5, '#983e61', .8, .25),
      (1.7, .78, 4.8, 39, 9, 3.8, '#8f385b', 1, 1/3),
      (4.8, .42, 4.0, 39, 12, 4.0, '#983e61', 1, 1/3),
      (3.2, .11, 4.6, 35, 11, 3.2, '#983e61', 1, 1/3),
      (1.2, .08, 2.9, 40, 17, 2.3, '#ffdfbc', .98, 1/3),
      (2.3, .47, 3.7, 35, 16, 2.4, '#ffdbbc', .97, 1/3),
      (5.0, .75, 3.2, 34, 17, 2.6, '#fff0cf', .96, 1/3),
  ]:
    age = (w/tau + age0) % 1
    strength = 1 - cos(pi*age)**6
    start = launch - tau*age*rate + .6*radians(spin)
    ink += ribbon(start, sweep, r0, r1, width*strength, tint, alpha*strength, launch)

  # The central whorl makes one full revolution in eight seconds.
  ink += ribbon(-phase+.4, 8.45, 23, 1.85, 3.15, '#8a3756', 1, 1.7)
  ink += ribbon(-phase+2.5, 7.0, 19, 2.2, 1.84, '#ffdda9', .98, .3)
  ink += ribbon(-phase+4.5, 3.9, 18, 5, 2.05, '#9a3859', .92, .75)
  ink += ribbon(-phase+3.8, 4.4, 7.8, .65, 1.55, '#ffe1ad', .96, 1.8)
  # Slender outer strokes follow the same folds as the red edge.
  fringe = ''
  for start in (0, pi/2, pi, 3*pi/2):
    az = start - w/4 + .5*radians(spin)
    bias = .82 + .34*sin(az + w)
    fringe += ribbon(az, 1.7, 51, 39, 2.3*bias, '#eba0ac', .92, az)
    ink += ribbon(az+.72, 1.18, 47, 38, 1.85*bias, '#d0a6f3', 1, az)
  return body, ink, fringe


def scene(f, anim=None):
  return draw_frame(f % FAST_FRAMES, f % LOOP_FRAMES, anim)


def draw_frame(f, atmosphere_frame, anim=None):
  """Draw continuous loop time. Keep the unwrapped endpoint testable."""
  w = tau * f / FAST_FRAMES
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
  p = f'<clipPath id="ball"><circle r="{RADIUS}"/></clipPath><g clip-path="url(#ball)">'
  p += oval(0, 0, RADIUS+3, RADIUS+3)
  p += atmosphere(tau * atmosphere_frame / LOOP_FRAMES, C, w)

  # Great Red Spot
  storm_sc = 1 if anim is None else anim['storm']
  if storm_sc > 0:
    spin = 0 if anim is None else anim['spin']
    ring_d, st = storm_collar(w, spin, C)
    ef = 'translate(66 44) scale(1 .5)'
    bd, ink, fringe = storm_interior(w, spin)
    arms_svg = group(ef, ink)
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

    st += f'<g clip-path="url(#grsring)">{group(ef, fringe)}</g>'

    # Storm body
    st += f'<path transform="{ef}" d="{bd}" fill="url(#stormg)"/>'

    st += f'<g clip-path="url(#grs)">{arms_svg}<rect x="10" y="10" width="112" height="68" fill="url(#grsshade)"/></g>'

    st += (f'<g clip-path="url(#grs)"><path transform="{ef}" d="{bd}" '
           'fill="none" stroke="url(#grsrim)" stroke-width="3"/></g>')
    sx, sy = storm_drift(w)
    st_tr = f'translate({sx:.3f} {sy:.3f}) translate(66 44) rotate(33.7) scale(.934 1) rotate(-33.7) translate(-66 -44)'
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
  Path('planet.svg').write_bytes(scene(0))
  if 'build' in sys.argv:
    def render(i):
      return sp.check_output(['rsvg-convert'], input=scene(i))
    with cf.ThreadPoolExecutor(6) as pool, sp.Popen(
        f'ffmpeg -loglevel error -y -framerate {FPS} -f image2pipe -c:v png -i - '
        '-vf scale=out_color_matrix=smpte170m:out_range=tv,format=yuv420p '
        '-c:v libx264 -threads 10 -preset fast -qp 5 -profile:v high -level:v 6.0 '
        f'-g {LOOP_FRAMES} -bf 0 -sc_threshold 0 -colorspace smpte170m -color_primaries smpte170m '
        '-color_trc smpte170m -color_range tv '
        '-x264-params colorprim=smpte170m:transfer=smpte170m:colormatrix=smpte170m '
        '-movflags +faststart+write_colr 5-jupiter.mp4'.split(),
        stdin=sp.PIPE,
    ) as enc:
      for frame in pool.map(render, range(LOOP_FRAMES)):
        enc.stdin.write(frame)
    assert enc.returncode == 0
    sp.check_call('ffmpeg -loglevel error -y -i 5-jupiter.mp4 -frames:v 1 -pix_fmt bgra -lossless 1 5-jupiter.webp'.split())
