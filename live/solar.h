#pragma once
#include "layout.h"
#include <limits.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>

// Opt in when path is an exact solar loop/intro in a theme dir containing 9-solar-system.mp4.
static int solar_view(const char *path, const char *folder, char *loops_dir) {
    if (!path || !folder || !loops_dir) return 0;
    const char *name = strrchr(path, '/');
    size_t flen = strlen(folder);
    if (!name || (size_t)(name - path) < flen || strncmp(name - flen, folder, flen) != 0) return 0;
    for (int i = 0; i < 9; ++i) {
        char file[64];
        snprintf(file, sizeof file, "/%s.mp4", stems[i]);
        if (strcmp(name, file) != 0) continue;
        int n = snprintf(loops_dir, PATH_MAX, "%.*s/loops", (int)(name - path - flen), path);
        if (n <= 0 || n >= PATH_MAX) return 0;
        char overview[PATH_MAX];
        int m = snprintf(overview, sizeof overview, "%s/%s.mp4", loops_dir, stems[8]);
        struct stat st;
        if (m > 0 && m < (int)sizeof overview && stat(overview, &st) == 0 && S_ISREG(st.st_mode)) {
            return i + 1;
        }
        return 0;
    }
    return 0;
}

#ifdef SOLAR_RENDER
// Resolve the best stream path for a solar view (1..9).
// For solo planets (1..8), prefers a fresh compact 1600x1600 portrait when present.
static bool solar_stream_path(const char *loops_dir, int view, char *out, size_t out_sz, bool *is_portrait_crop) {
    if (!loops_dir || !*loops_dir || view < 1 || view > 9 || !out || out_sz == 0) return false;
    if (is_portrait_crop) *is_portrait_crop = false;
    char full[PATH_MAX];
    int n_full = snprintf(full, sizeof full, "%s/%s.mp4", loops_dir, stems[view - 1]);
    if (n_full <= 0 || n_full >= (int)sizeof full) return false;
    if (view == 9) {
        struct stat st;
        if (stat(full, &st) != 0 || !S_ISREG(st.st_mode)) return false;
        return snprintf(out, out_sz, "%s", full) < (int)out_sz;
    }
    char portrait[PATH_MAX];
    int n_port = snprintf(portrait, sizeof portrait, "%s/.solar-portraits/%s.mp4", loops_dir, stems[view - 1]);
    char backdrop[PATH_MAX];
    int n_bg = snprintf(backdrop, sizeof backdrop, "%s/.solar-portraits/%s-bg.png", loops_dir, stems[view - 1]);
    struct stat st_p, st_b, st_f;
    bool has_p = n_port > 0 && n_port < (int)sizeof portrait &&
                 stat(portrait, &st_p) == 0 && S_ISREG(st_p.st_mode);
    bool has_b = n_bg > 0 && n_bg < (int)sizeof backdrop &&
                 stat(backdrop, &st_b) == 0 && S_ISREG(st_b.st_mode);
    bool has_f = stat(full, &st_f) == 0 && S_ISREG(st_f.st_mode);
    if (has_p && has_b && (!has_f || (st_p.st_mtime >= st_f.st_mtime && st_b.st_mtime >= st_f.st_mtime))) {
        if (is_portrait_crop) *is_portrait_crop = true;
        return snprintf(out, out_sz, "%s", portrait) < (int)out_sz;
    }
    if (has_f) {
        return snprintf(out, out_sz, "%s", full) < (int)out_sz;
    }
    return false;
}
#endif
