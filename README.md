# Omarchy Solar System Wallpapers

Procedural, **Omarchy-themable** 4K Solar System animated wallpapers, lossless stills, and start intros crafted in a flat-cutout + dry-brush visual language.

![Omarchy Solar System Wallpapers — Catppuccin Mocha](docs/previews/collection-catppuccin.png)

## Highlights

- **Pure-stdlib 4K SVG pipeline:** Zero pip dependencies — generates crisp 3840×2160 lossless WebP stills, seamless 24 fps H.264 loops, and 30 fps 5.5 s start intros via `rsvg-convert` and `ffmpeg`.
- **Dynamic Omarchy theming:** Every fill, stop, glaze, and stroke resolves from your active Omarchy `colors.toml` across dark, light, and monochrome themes — zero hardcoded hex literals in `solar/planets/*.py`.
- **Calm, hypnotic dual-clock motion:** Every wallpaper is paced to Jupiter's unhurried feel with per-planet seamless loop durations (`16 s` gas giants, `24 s` ice giants, `48 s` rocky globes & Solar System diorama) over a shared `8 s` fast clock for moons, plumes, eyes, and stars.
- **Playable via `owe`:** Ships with lossless frame-0 stills, matching MP4 loops, and one-shot start intros ready for Omarchy's animated wallpaper engine.
- **Auto-retheme on theme switch:** Includes a non-blocking `theme-set` hook that prioritizes the active solar wallpaper first and rebuilds the rest in the background.

## Collection (All 9 Production-Ready)

| # | Stem | Loop | Companions | Signature Features |
|---|------|------|------------|--------------------|
| 1 | `1-mercury` | 48 s | — | 3D rotating `SphereSurface`, Caloris & Pantheon Fossae, Discovery/Enterprise/Beagle Rupes scarps, softened graphite craters, secondary chains, Kuiper/Debussy/Hokusai rays, subsolar corona & calm 5-filament sodium plasma tail |
| 2 | `2-venus` | 16 s | — | 9 calm retrograde cutout ribbons with counter-eddies, spherical UV-absorber & golden crest streaks, mini-GRS north polar dipole collar & dense golden scattering rim |
| 3 | `3-earth` | 48 s | Luna | 3D rotating continents, rainforest canopies, Arctic polar cap, dark-mode city-light constellations, ocean sunglint, calm co-drifting clouds, 6-arm comma cyclone & gossamer 3-curtain silk Aurora Borealis |
| 4 | `4-mars` | 48 s | Phobos, Deimos | Valles Marineris & Noctis Labyrinthus, weathered Olympus Mons & Tharsis Montes with billowing lee-wave veils, 6 spiral Chasma Boreale troughs, calm dust fronts, twilight cirrus & breathing salmon-gold limb glow |
| 5 | `5-jupiter` | 16 s | 4 Galilean + 9 minor | Velvety 3D sunlit underpainting, multi-hue belt glazes, Juno equatorial plume festoons, north-polar cyclone crown, southern Oval BA & String-of-Pearls, GRS with seating shadow & upper-right scattering glow |
| 6 | `6-saturn` | 16 s | 5 major + 4 minor | Monumental oblate globe (`SOLO_SCALE=0.88`) matching Jupiter's poster weight, polar hexagon (1 facet/16 s), Dragon Storm & wake, C/B/Cassini+Huygens/A/Encke/Keeler/braided-F rings with Keplerian shimmer arcs & diamond glints |
| 7 | `7-uranus` | 24 s | 5 major + 2 minor | 98° sideways axial tilt, 8 calm misty cyan/mint cutout bands, soft JWST-inspired polar cyclone cap, sheared Berg oval eddy, vertical ring shadow & eccentric Epsilon ring with ice-shimmer arcs & diamond glints |
| 8 | `8-neptune` | 24 s | 5 moons (Triton plume) | 8 calm cobalt/periwinkle/ice jets with cirrus shadow relief, 12-ribbon Great Dark Spot & collar-hugging cirrus, Scooter (1 rev/24 s), Dark Spot 2 & continuously orbiting 4-arc Adams ring |
| 9 | `9-solar-system` | 48 s | Composes 1–8 | Full-screen fake-3D Paper Mario diorama (no medallion), nebula stage wings, hanging stars, 3D orbital grooves with gliding comet trails, asteroid belt, cut-paper Sun with curling prominence loops & convection vortex, plus die-cut standees & mini moons |

## Visual Gallery

### Full-Screen Paper Mario Solar System Diorama (`9-solar-system`)

![Full-screen fake-3D Paper Mario Solar System diorama — Catppuccin Mocha](docs/previews/solar-system-catppuccin.png)

### Adaptive Light Theme (`catppuccin-latte`)

![Omarchy Solar System Wallpapers — Catppuccin Latte](docs/previews/collection-latte.png)

### Close-Up Craft: 3D Jupiter & Monumental Saturn

| 3D Jupiter (`5-jupiter`) | Monumental Saturn (`6-saturn`) |
|--------------------------|--------------------------------|
| ![Jupiter detail preview](docs/previews/jupiter-detail.png) | ![Saturn detail preview](docs/previews/saturn-detail.png) |

## Quick Start & Installation

Requires Python 3.12+ (pure stdlib — no pip dependencies), `rsvg-convert`, and `ffmpeg`.

```bash
# List wallpapers and detected Omarchy themes
./bin/omarchy-solar list
./bin/omarchy-solar themes

# Preview a wallpaper across dark & light themes
./bin/omarchy-solar preview 6-saturn --theme-sheet

# Preview all 9 wallpapers as a 3x3 contact sheet
./bin/omarchy-solar preview all --theme catppuccin --collection-sheet

# Verify SVG IDs, unwrapped loop seams, dual clock, and intro handoff
./bin/omarchy-solar verify all --theme catppuccin

# Build 4K lossless WebP stills, 24 fps loops, and 30 fps intros
# Outputs to ${XDG_CACHE_HOME:-~/.cache}/omarchy/solar-wallpapers/<theme>/
./bin/omarchy-solar build all --theme catppuccin --out-dir dist/catppuccin

# Use hardware VA-API H.264 encoding when available (falls back to libx264)
./bin/omarchy-solar build all --theme tokyo-night --encoder auto

# Fast still-only build (used on rapid theme switches)
./bin/omarchy-solar build all --theme gruvbox --still-only

# Preview install actions without modifying ~/.config/omarchy/
./bin/omarchy-solar install all --theme catppuccin --src-dir dist/catppuccin --dry-run

# Install built wallpapers into ~/.config/omarchy/backgrounds/<theme>/ and activate
./bin/omarchy-solar install all --theme catppuccin --src-dir dist/catppuccin --set
owe refresh
```

### Automatic Re-Theming on Omarchy Theme Switch

Put `omarchy-solar` on `PATH` and install the bundled `theme-set` hook (see [docs/THEMING.md](docs/THEMING.md) for all options):

```bash
ln -sfn "$PWD/bin/omarchy-solar" ~/.local/bin/omarchy-solar
cat > ~/.config/omarchy/solar-wallpapers.conf <<EOF
OMARCHY_SOLAR_REPO="$PWD"
OMARCHY_SOLAR_TARGETS="all"
OMARCHY_SOLAR_ENCODER="auto"
EOF
omarchy hook install theme-set "$PWD/hooks/theme-set.d/50-solar-wallpapers"
```

You can also inspect hook instructions anytime via `./bin/omarchy-solar hook-info`.

## Calm Dual-Clock Cadence

| Clock | Duration | Frames | What Rides On It |
|-------|----------|--------|------------------|
| Fast (`fast_frames`) | 8 s | 192 @ 24 fps | Moon orbits/blinks, geyser plumes, eye drifts, twinkling stars, GRS/polar ripple timing |
| Slow (`loop_frames`) | 16 s / 24 s / 48 s | 384 / 576 / 1152 @ 24 fps | Gas giant belts (`16 s`), ice giant belts/rings (`24 s`), rocky globes & Solar System diorama orbits (`48 s`) |
| Intro (`INTRO_FRAMES`) | 5.5 s | 165 @ 30 fps | One-shot start animation landing **byte-for-byte** on `scene(0)` |

Every `loop_frames` value is an exact integer multiple of `fast_frames = 192`, and `9-solar-system`'s `1152`-frame cycle divides evenly across all embedded planets. `solar/verify.py` tests unwrapped frame continuity at every 192-frame boundary.

## Arch / Omarchy Package (`PKGBUILD`)

The repository ships a standard Arch Linux `PKGBUILD`, `omarchy-solar-wallpapers.install` scriptlet, and `LICENSE` (MIT):

- Installs `/usr/bin/omarchy-solar` and the `solar` Python package via `python-build` / `python-installer`
- Installs the `theme-set` hook to `/usr/share/omarchy-solar-wallpapers/hooks/50-solar-wallpapers` (works out of the box with no `OMARCHY_SOLAR_REPO` needed)
- Stores runtime builds and previews under `${XDG_CACHE_HOME:-~/.cache}/omarchy/solar-wallpapers/` so `/usr` stays read-only
- Optional hardware H.264 encoding via `--encoder auto|vaapi` (`libva`)

Validate packaging scripts locally with `make pkg-check`.

## Preserved Reference Baseline (`outputs/`)

The original Catppuccin Jupiter generator and production 4K artifacts remain untouched in `outputs/`:

- `outputs/planet.py`, `outputs/intro.py`, `outputs/check_loop.py`
- `outputs/planet.svg`, `outputs/5-jupiter.webp`, `outputs/5-jupiter.mp4`, `outputs/5-jupiter-intro.mp4`, `outputs/detail.png`

Run `python3 outputs/check_loop.py` at any time to verify the preserved baseline.

## Documentation

- [docs/STYLE_GUIDE.md](docs/STYLE_GUIDE.md) — Visual craft charter, dual-clock cadence, dark/light theming rules
- [docs/PLANET_SPECS.md](docs/PLANET_SPECS.md) — Complete scientific & artistic landmark inventory
- [docs/THEMING.md](docs/THEMING.md) — `colors.toml` mapping, theme sheets & `theme-set` hook setup

## Tests & Verification

```bash
make test
make check-loop
make pkg-check
```
