#pragma once
#include "layout.h"
#include <math.h>
#include <stdbool.h>

// Each leg uses two streams, the overview and exactly one portrait. A new
// selection can reverse that leg, but can replace a portrait only at t = 0.
static int camera_advance(int portrait, int target, double dt, double *t, double *velocity) {
    bool inward = target == portrait;
    double speed = inward ? 1.0 / 1.62 : -1.0 / 1.32;
    double dv = 10.0 * dt;
    *velocity += fmax(-dv, fmin(dv, speed - *velocity));
    *t = fmax(0.0, fmin(1.0, *t + dt * *velocity));
    if (inward && *t >= 1.0) return portrait;
    if (!inward && *t <= 0.0) return 9;
    return 0;
}

struct cam_pose {
    double ax, ay, cx, cy, zoom, progress, portrait_scale;
};

// Use the timestamp of the overview texture. The portrait and the magnified
// globe must stay coincident even between video frames on a faster display.
static struct cam_pose camera_pose_for(int portrait, double pts, double t) {
    const struct orbit *o = &orbits[portrait - 1];
    double a = M_PI * (o->phase / 180.0 + 2.0 * o->turns * pts / PERIOD);
    double z = o->distance * sin(a);
    double x = o->distance * cos(a);
    double y = z * tilt_y;
    double scale = CAMERA_Z / (CAMERA_Z - z);
    double r = ROLL * M_PI / 180.0;
    double ax = 2.0 * (SUN_X + scale * (x * cos(r) - y * sin(r)));
    double ay = 2.0 * (SUN_Y + scale * (x * sin(r) + y * cos(r)));
    double u = t * t * (3.0 - 2.0 * t);
    double ratio = o->portrait / (scale * o->radius);
    double zoom = pow(ratio, u);
    return (struct cam_pose) {
        .ax = ax, .ay = ay,
        .cx = (ax - 1920.0) * (1.0 - u), .cy = (ay - 1080.0) * (1.0 - u),
        .zoom = zoom, .progress = u, .portrait_scale = zoom / ratio,
    };
}
