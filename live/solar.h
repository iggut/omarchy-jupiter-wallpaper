#pragma once
#include "layout.h"
#include <sys/stat.h>
#include <string.h>
#include <stdio.h>
#include <limits.h>

// Only opt in for exact companion paths in a directory with a fresh atlas.
static int solar_view(const char *path, const char *folder, char *atlas) {
    const char *name = strrchr(path, '/');
    if (!name || name - path < (long)strlen(folder) || strncmp(name - strlen(folder), folder, strlen(folder))) return 0;
    for (int i = 0; i < 9; ++i) {
        char file[64];
        snprintf(file, sizeof file, "/%s.mp4", stems[i]);
        if (strcmp(name, file)) continue;
        int n = snprintf(atlas, PATH_MAX, "%.*s/loops/.solar-atlas.mp4",
                         (int)(name - path - strlen(folder)), path);
        struct stat a, b;
        if (n > 0 && n < PATH_MAX && !stat(atlas,&a) && S_ISREG(a.st_mode) &&
            !stat(path,&b) && a.st_mtime >= b.st_mtime) return i + 1;
    }
    return 0;
}
