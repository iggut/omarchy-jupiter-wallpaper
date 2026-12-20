# Omarchy Solar System Wallpapers

Procedural, **Omarchy-themable** 4K Solar System animated wallpapers, lossless stills, and start intros matching the flat-cutout + dry-brush craft of the reference Jupiter wallpaper.

![Jupiter and Galilean moons preview](outputs/detail.png)

## Collection (All 9 Production-Ready)

| # | Stem | Status | Description |
|---|------|--------|-------------|
| 1 | `1-mercury` | **production** | Caloris & Rembrandt basins, Discovery Rupes scarps, Kuiper/Debussy rays & sodium tail |
| 2 | `2-venus` | **production** | Retrograde Y-chevron sulfuric cloud deck & north polar dipole |
| 3 | `3-earth` | **production** | Rotating continents, cyclones, aurora borealis & hero Moon (Luna) |
| 4 | `4-mars` | **production** | Valles Marineris, Olympus Mons, Chasma Boreale & Phobos/Deimos |
| 5 | `5-jupiter` | **production** | Turbulent shear belts, Great Red Spot, 4 Galilean & 9 minor moons |
| 6 | `6-saturn` | **production** | Silky oblate belts, polar hexagon, Cassini-split rings & 9 moons |
| 7 | `7-uranus` | **production** | 98° sideways ice giant, Epsilon vertical ring & 7 moons |
| 8 | `8-neptune` | **production** | Supersonic cobalt jets, Great Dark Spot, Scooter & Triton plume |
| 9 | `9-solar-system` | **production** | Full-screen fake-3D Paper Mario diorama combining all 8 solo planets |

Every wallpaper reads semantic tokens from any Omarchy `colors.toml` (dark, light, or monochrome). On Catppuccin Mocha, `5-jupiter` stays **byte-for-byte identical** to the preserved baseline in `outputs/`.

## Quick Start

Requires Python 3.12+ (pure stdlib — no pip dependencies), `rsvg-convert`, and `ffmpeg`.

```bash
# List wallpapers and detected Omarchy themes
./bin/omarchy-solar list
./bin/omarchy-solar themes

# Preview a wallpaper across dark & light themes
./bin/omarchy-solar preview 6-saturn --theme-sheet

# Preview all 9 wallpapers as a 3x3 contact sheet
./bin/omarchy-solar preview all --theme catppuccin --collection-sheet

# Verify SVG IDs, unwrapped loop seam, dual clock, and intro handoff
./bin/omarchy-solar verify all --theme catppuccin

# Build 4K lossless WebP still, 24 fps 16 s loop, and 30 fps 5.5 s intro
# Outputs to ${XDG_CACHE_HOME:-~/.cache}/omarchy/solar-wallpapers/<theme>/
./bin/omarchy-solar build all --theme tokyo-night

# Use hardware VA-API H.264 encoding when available (falls back to libx264)
./bin/omarchy-solar build all --theme tokyo-night --encoder auto

# Write outputs to an explicit local directory instead of XDG cache
./bin/omarchy-solar build all --theme catppuccin --out-dir dist/catppuccin

# Fast still-only build (used on rapid theme switches)
./bin/omarchy-solar build all --theme gruvbox --still-only

# Preview install actions without touching ${XDG_CONFIG_HOME:-~/.config}/omarchy/
./bin/omarchy-solar install all --theme catppuccin --dry-run
```

## Automatic Re-Theming on Omarchy Theme Switch

See [docs/THEMING.md](docs/THEMING.md) or run:

```bash
./bin/omarchy-solar hook-info
```

## Arch / Omarchy Package (`PKGBUILD`)

The repository ships a standard Arch Linux `PKGBUILD`, `omarchy-solar-wallpapers.install` scriptlet, and `LICENSE` (MIT):

- Installs `/usr/bin/omarchy-solar` and the `solar` Python package via `python-build` / `python-installer`
- Installs the `theme-set` hook to `/usr/share/omarchy-solar-wallpapers/hooks/50-solar-wallpapers` (works out of the box with no `OMARCHY_SOLAR_REPO` needed)
- Stores runtime builds and previews under `${XDG_CACHE_HOME:-~/.cache}/omarchy/solar-wallpapers/` so `/usr` stays read-only
- Optional hardware H.264 encoding via `--encoder auto|vaapi` (`libva`)

Validate packaging scripts locally with `make pkg-check`.

## Preserved Jupiter Reference (`outputs/`)

The original Catppuccin Jupiter generator and production 4K artifacts remain untouched in `outputs/`:

- `outputs/planet.py`, `outputs/intro.py`, `outputs/check_loop.py`
- `outputs/planet.svg`, `outputs/5-jupiter.webp`, `outputs/5-jupiter.mp4`, `outputs/5-jupiter-intro.mp4`, `outputs/detail.png`

Run `python3 outputs/check_loop.py` at any time to verify the golden Jupiter build.

## Documentation

- [docs/STYLE_GUIDE.md](docs/STYLE_GUIDE.md) — Jupiter quality & style charter, dual-clock cadence, dark/light theming rules
- [docs/PLANET_SPECS.md](docs/PLANET_SPECS.md) — Complete scientific & artistic landmark inventory
- [docs/THEMING.md](docs/THEMING.md) — `colors.toml` mapping, theme sheets & `theme-set` hook setup

## Tests & Checks

```bash
make test
make check-loop
make pkg-check
```
