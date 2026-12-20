# Omarchy Theming & Auto-Rebuild Hook

Every wallpaper in `solar/` derives its colors dynamically from Omarchy's standard `colors.toml` palette — no planet hardcodes hex values.

## 1. How Theme Loading Works (`solar/theme.py`)

`load_theme(spec)` respects XDG & Omarchy environment variables (`XDG_CONFIG_HOME`, `XDG_STATE_HOME`, `XDG_CACHE_HOME`, `XDG_RUNTIME_DIR`, `OMARCHY_PATH`) and accepts:
- `"current"` — reads `${XDG_STATE_HOME:-~/.local/state}/omarchy/current/theme.name` and `${XDG_STATE_HOME:-~/.local/state}/omarchy/current/theme/colors.toml`.
- A theme slug or display name (e.g. `"tokyo-night"` or `"Tokyo Night"`) — loads stock `${OMARCHY_PATH:-/usr/share/omarchy}/themes/<slug>/colors.toml` and overlays `${XDG_CONFIG_HOME:-~/.config}/omarchy/themes/<slug>/colors.toml` if present.
- A direct path to any `colors.toml` file.

### Primary `omarchy-theme-color` Resolver + Offline Fallback
`solar/theme.py` invokes `omarchy-theme-color --file <colors.toml> --all` as its primary resolver so legacy aliases (`bg`/`fg`, `color0..15`, `purple`, `light.mode`, `theme_type`, and auto-derived shades) match Omarchy identically. For stock + user overlay themes, it merges both TOML files into a temporary directory (preserving `light.mode`) before invoking `omarchy-theme-color`.

When `omarchy-theme-color` is unavailable (e.g., offline environments, clean chroots, or `OMARCHY_SOLAR_NO_OMARCHY_THEME_COLOR=1`), it falls back to a pure-Python `tomllib` reader with Omarchy's legacy alias cascade.

### Catppuccin Mocha Exact Reference
When loading `catppuccin` with Mocha's canonical colors (`background = "#1e1e2e"`, `magenta = "#f5c2e7"`, `accent = "#89b4fa"`), `solar/theme.py` returns the exact reference hex palette so Jupiter renders **byte-for-byte identical** to `outputs/planet.py`.

### Dark vs. Light vs. Monochrome Themes
- **Dark themes (`mode = "dark"`):** `void == ink` (blended from `dark_background` and `background`). Luminous `sky_start → sky_end` gradient with WCAG contrast safeguards against `ink`.
- **Light themes (`mode = "light"`, e.g. `catppuccin-latte`, `rose-pine`, `flexoki-light`, `lupine`, `white`):** `void = background` (light paper backdrop), high-contrast dark `ink` cutouts, and a soft pastel medallion gradient separated visibly from `void`.
- **Monochrome themes (`vantablack`, `white`, `solitude`):** Detected by low accent saturation; shifts luminance cleanly so the medallion, bands, and companions stay crisp.

## 2. XDG Cache Paths & Hardware Encoding

By default, builds and previews are stored outside the repo / `/usr`:
- Builds: `${XDG_CACHE_HOME:-~/.cache}/omarchy/solar-wallpapers/<theme>/` (override with `--out-dir` / `--src-dir`)
- Previews: `${XDG_CACHE_HOME:-~/.cache}/omarchy/solar-wallpapers/previews/` (override with `--out`)
- Installed backgrounds: `${XDG_CONFIG_HOME:-~/.config}/omarchy/backgrounds/<theme>/` (override with `--dest-dir`)
- Hook log: `${XDG_STATE_HOME:-~/.local/state}/omarchy/solar-wallpapers/build.log`

### Encoder Backends (`--encoder x264|vaapi|auto`)
- `x264` (CLI default): archival `libx264` (`-qp 5`, `-level:v 6.0`, `smpte170m`, TV range, `+faststart+write_colr`).
- `vaapi`: hardware `h264_vaapi` (`-qp 12`, probes `/dev/dri/renderD*` with a 1-frame 4K `setparams`+`hwupload` test, preserves `smpte170m` + TV range + `+faststart+write_colr`).
- `auto` (hook default): picks `vaapi` when a working H.264 VA-API render node is detected, otherwise falls back cleanly to `x264`.

## 3. Previewing Themes

```bash
# Compare one wallpaper across 4 themes (dark + light)
./bin/omarchy-solar preview 5-jupiter --theme-sheet --out dist/previews/jupiter-themes.png

# Custom theme list
./bin/omarchy-solar preview 9-solar-system --theme-sheet --themes catppuccin,nord,everforest,rose-pine

# 3x3 contact sheet of all 9 wallpapers in any theme
./bin/omarchy-solar preview all --theme tokyo-night --collection-sheet
```

## 4. Installing the Automatic `theme-set` Hook

The hook works both from a **system package install** (`omarchy-solar` on `PATH`, no config file required) and from a **git checkout** (`OMARCHY_SOLAR_REPO`).

### Packaged Install (`PKGBUILD`)
```bash
omarchy hook install theme-set /usr/share/omarchy-solar-wallpapers/hooks/50-solar-wallpapers
```

### Git Checkout
```bash
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/omarchy"
cat > "${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/solar-wallpapers.conf" <<'EOF'
OMARCHY_SOLAR_REPO="/home/iggut/Projects/omarchy-jupiter-wallpaper"
OMARCHY_SOLAR_TARGETS="all"
OMARCHY_SOLAR_ENCODER="auto"
EOF
omarchy hook install theme-set hooks/theme-set.d/50-solar-wallpapers
```

Optional keys in `${XDG_CONFIG_HOME:-~/.config}/omarchy/solar-wallpapers.conf`:
- `OMARCHY_SOLAR_BIN`: explicit path to `omarchy-solar`
- `OMARCHY_SOLAR_REPO`: path to a git checkout (used if `OMARCHY_SOLAR_BIN` is unset)
- `OMARCHY_SOLAR_TARGETS`: `"all"` or comma-separated targets (e.g. `"5-jupiter,6-saturn,9-solar-system"`)
- `OMARCHY_SOLAR_ENCODER`: `"auto"` (default), `"vaapi"`, or `"x264"`
- `OMARCHY_SOLAR_STILL_ONLY`: `"1"` to build only lossless WebP stills
- `OMARCHY_SOLAR_AUTO_SET`: `"1"` to call `omarchy theme bg set` even when a non-solar wallpaper was active

### Active-Wallpaper-First Behavior
On every theme switch, the hook:
1. Resolves `THEME_SLUG` and `EXPECTED_HASH` via `omarchy-solar theme-hash --theme <theme> --with-slug`, exiting immediately if `${XDG_CONFIG_HOME:-~/.config}/omarchy/backgrounds/<theme>/.solar-theme-hash` already matches.
2. Detects whether `${XDG_STATE_HOME:-~/.local/state}/omarchy/current/background` is one of the configured solar stems (`1-mercury`..`9-solar-system`).
3. Acquires a per-theme `flock` and runs under `nice -n 15` (+ `ionice -c 3` when available):
   - **Phase 1a (< 1 s, active solar stem only):** builds `--still-only`, installs with `--no-hash --no-cache` and `--set` (only if the theme is still current).
   - **Phase 1b:** builds remaining stills and installs with `--no-hash` (or writes hash if `OMARCHY_SOLAR_STILL_ONLY=1`).
   - **Phase 2a (active solar stem only):** encodes loop + intro using `OMARCHY_SOLAR_ENCODER`, installs, and calls `owe refresh` if the theme is still current.
   - **Phase 2b:** encodes remaining loops + intros, installs (writing `.solar-theme-hash` and refreshing `omarchy theme bg cache`), and calls `owe refresh` if the theme is still current.
