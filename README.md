# Omarchy Solar System Wallpapers

Eight planet portraits and a Solar System in motion. Layered cutouts, textured cloud belts, and sweeping stardust take their colors from your Omarchy theme.

[**Download v0.2.0**](https://github.com/iggut/omarchy-jupiter-wallpaper/releases/tag/v0.2.0) · [Live transitions](#quick-start-on-omarchy) · [Gallery](#gallery) · [Theme setup](docs/THEMING.md)

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/previews/solar-system-catppuccin.png">
  <img src="docs/previews/solar-system-catppuccin.webp" alt="Eight planets orbit a glowing Sun through pink and lavender stardust." width="100%">
</picture>

*Catppuccin Mocha · Full 96-second orbit at 8 fps for the web · [View still](docs/previews/solar-system-catppuccin.png)*

Each wallpaper renders a **3840 × 2160** lossless WebP still, a seamless **24 fps** MP4 loop, and a **5.5-second** intro.

## Quick start on Omarchy

### Install the ready-made Catppuccin collection

Select **Catppuccin** in Omarchy. Run these commands as your desktop user. The live camera requires **OWE 0.2.20** and VA-API decoding for **3840 × 2160 H.264** (plus optional **1600 × 1600 HEVC** portraits). Check your version with `owe --version`.

```bash
sudo pacman -S --needed base-devel git meson ninja python librsvg ffmpeg curl
git clone --depth 1 --branch v0.2.0 https://github.com/iggut/omarchy-jupiter-wallpaper.git
cd omarchy-jupiter-wallpaper
./live/setup install
```

Open Omarchy’s background picker, select **9-solar-system**, then choose a planet. The first launch can take about 15 seconds. Switching between the nine views keeps the clock running.

The installer downloads **1.9 GB**, checks both files, replaces matching Catppuccin wallpapers, builds a user-local player and restarts your OWE user service. Allow **6 GB of free space** for downloads, extraction and installation. Your current theme and wallpaper selection stay unchanged.

- **Ordinary playback** — Run `./live/setup wallpapers` instead of `install` to skip the custom player and live video. This also works on other OWE versions.
- **Undo live switching** — Run `./live/setup disable` to restore the stock player and keep your wallpapers.
- **Arch package users** — Use `omarchy-solar-live` in place of `./live/setup`. See [Arch package](#arch-package).

See the [live camera guide](live/README.md) for GPU checks, custom themes, upgrades and troubleshooting.

### Render your own theme

From the repository directory, use Python 3.12 or later, `librsvg` (in-process via `ctypes` with `rsvg-convert` fallback) and FFmpeg.

```bash
# Render and activate the Solar System in your current theme.
./bin/omarchy-solar build 9-solar-system --theme current --encoder auto
./bin/omarchy-solar install 9-solar-system --theme current --set
owe refresh
```

Use a target from the collection table to build another wallpaper, or use `all` in both commands to add the entire collection to Omarchy’s background picker. Omit `--set` to install without selecting a wallpaper. Add `--still-only` to the build for a static preview or `--dry-run` to the install to see which files will be copied.

Builds default to `${XDG_CACHE_HOME:-~/.cache}/omarchy/solar-wallpapers/<theme>/`. Each full build contains a lossless WebP still, `loops/<target>.mp4`, and `intros/<target>.mp4`. Installation copies these into `${XDG_CONFIG_HOME:-~/.config}/omarchy/backgrounds/<theme>/`. Set a custom build path with `--out-dir` and pass the same path to install with `--src-dir`.

For live transitions in your current theme, build and install `all` (which also emits compact `1600×1600` `.solar-portraits/` streams in a single pass unless `--no-portraits` is passed), then run `./live/setup build`.

The default encoder is `libx264`. Use `--encoder auto` to try VA-API H.264 on supported hardware with a fallback to `libx264`.

## Gallery

The same nine scenes in a dark and a light theme. Read each grid left to right, top to bottom, in [collection order](#collection).

### Catppuccin Mocha

![Mocha gallery with Mercury, Venus, Earth, Mars, Jupiter, Saturn, Uranus, Neptune, and the Solar System](docs/previews/collection-catppuccin.png)

### Catppuccin Latte

![The same nine wallpapers in the light Catppuccin Latte palette](docs/previews/collection-latte.png)

#### Jupiter and Saturn up close

| Jupiter | Saturn |
| --- | --- |
| ![Jupiter’s Great Red Spot, cloud belts, and moons in Mocha](docs/previews/jupiter-detail.png) | ![Saturn’s cloud belts, rings, and moons in Mocha](docs/previews/saturn-detail.png) |

### Continuous switching

The optional [live Solar System camera](live/README.md) keeps one playback clock across all nine views. This recording follows a flight from the Solar System to Jupiter, across to Saturn and back to the overview.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/previews/solar-system-catppuccin.png">
  <img src="docs/previews/live-camera.webp" alt="The camera follows Jupiter into its circular portrait, pulls back and flies to Saturn before returning to the Solar System." width="100%">
</picture>

## Collection

| Target | Loop | What you’ll see |
| --- | ---: | --- |
| `1-mercury` | 96 s | Rotating cratered terrain, the Caloris basin, and a faint sodium tail |
| `2-venus` | 96 s | Eleven retrograde cloud ribbons and an S-shaped polar vortex |
| `3-earth` | 96 s | Rotating continents, an Arctic ice cap, aurora, and Luna |
| `4-mars` | 96 s | Valles Marineris, Olympus Mons, polar spirals, Phobos, and Deimos |
| `5-jupiter` | 96 s | Shearing cloud belts, the Great Red Spot, four Galilean moons, and nine smaller moons |
| `6-saturn` | 96 s | A polar hexagon, Cassini-divided rings, and nine moons |
| `7-uranus` | 96 s | A sideways globe, an eccentric Epsilon ring, and seven moons |
| `8-neptune` | 96 s | The Great Dark Spot, bright cloud jets, and five moons, including Triton with a plume |
| `9-solar-system` | 96 s | Eight orbiting planets, solar flares, an asteroid belt, stardust, and all 37 moons |

The 24 fps loops layer slower planet motion over an 8-second cycle for details such as moon blinks and star twinkles. All nine wallpapers run for 96 seconds. Mercury completes two orbits and one rotation during that time. Each other planet completes one orbit. At a given playback time, both views share the same globe artwork, rotation, cloud motion, ring detail, sunlight and eclipses. All 37 moons keep their orbits and relative sizes in both views. Luna takes 24 seconds, Europa 16, and Io and Titan 8 each. The Sun and asteroid belt each repeat every 48 seconds. The 30 fps intro lasts 5.5 seconds and ends on the opening scene.

## Preview and change themes

```bash
./bin/omarchy-solar themes
./bin/omarchy-solar preview 6-saturn --theme-sheet
./bin/omarchy-solar preview all --theme catppuccin-latte --collection-sheet
```

`--theme` accepts `current`, a theme name, or a path to `colors.toml`. Previews go into the `previews/` directory under the wallpaper cache unless you specify `--out`.

The optional `theme-set` hook rebuilds wallpapers when you switch themes and prioritizes the active Solar System wallpaper. See the [theming guide](docs/THEMING.md) for setup and configuration.

## Arch package

Save the recipe and install script in the same directory and run `makepkg -si` there. The recipe downloads the source archive automatically. You can also place it alongside the other files.

- [PKGBUILD](https://github.com/iggut/omarchy-jupiter-wallpaper/releases/download/v0.2.0/PKGBUILD)
- [Install script](https://github.com/iggut/omarchy-jupiter-wallpaper/releases/download/v0.2.0/omarchy-solar-wallpapers.install)
- [Source archive](https://github.com/iggut/omarchy-jupiter-wallpaper/releases/download/v0.2.0/omarchy-solar-wallpapers-0.2.0.tar.gz)

The recipe verifies the source archive’s SHA-256 before building. After installation, use `omarchy-solar` in place of `./bin/omarchy-solar`. To enable the packaged hook, run this command.

```bash
omarchy hook install theme-set /usr/share/omarchy-solar-wallpapers/hooks/50-solar-wallpapers
```

## Verification and reference

```bash
make test
make verify THEME=catppuccin
make verify THEME=catppuccin-latte
make check-loop
make pkg-check
```

`make verify` checks SVG IDs, scene recurrence, and the intro handoff. To check the seam of an encoded MP4, run `./bin/omarchy-solar verify` for a single target with `--video /path/to/loop.mp4`. `make check-loop` checks the original Jupiter reference assets in `outputs/`.

- [Planet specifications](docs/PLANET_SPECS.md)
- [Style guide](docs/STYLE_GUIDE.md)
- [Theming and hook setup](docs/THEMING.md)
- [MIT license](LICENSE)
