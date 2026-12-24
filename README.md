# Omarchy Solar System Wallpapers

Eight planet portraits and one animated Solar System, drawn as layered cutouts with hand-painted textures. Each wallpaper adapts to your Omarchy theme and renders a 3840 × 2160 still, a seamless loop, and a short intro.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/previews/solar-system-catppuccin.png">
  <img src="docs/previews/solar-system-catppuccin.webp" alt="Eight planets orbit a glowing Sun through pink and lavender stardust." width="100%">
</picture>

*Solar System in Catppuccin Mocha. The web preview plays the full 96-second orbit at 8 fps. [Open the still image](docs/previews/solar-system-catppuccin.png).*

## Gallery

Both galleries follow the collection order below, left to right and top to bottom.

### Catppuccin Mocha

![Mocha gallery with Mercury, Venus, Earth, Mars, Jupiter, Saturn, Uranus, Neptune, and the Solar System](docs/previews/collection-catppuccin.png)

### Catppuccin Latte

![The same nine wallpapers in the light Catppuccin Latte palette](docs/previews/collection-latte.png)

| Jupiter | Saturn |
| --- | --- |
| ![Jupiter’s Great Red Spot, cloud belts, and moons in Mocha](docs/previews/jupiter-detail.png) | ![Saturn’s cloud belts, rings, and moons in Mocha](docs/previews/saturn-detail.png) |

## Collection

| Target | Loop | What you’ll see |
| --- | ---: | --- |
| `1-mercury` | 48 s | Rotating cratered terrain, the Caloris basin, and a faint sodium tail |
| `2-venus` | 16 s | Nine retrograde cloud ribbons and an S-shaped polar vortex |
| `3-earth` | 48 s | Rotating continents, an Arctic ice cap, aurora, and Luna |
| `4-mars` | 48 s | Valles Marineris, Olympus Mons, polar spirals, Phobos, and Deimos |
| `5-jupiter` | 16 s | Shearing cloud belts, the Great Red Spot, four Galilean moons, and nine smaller moons |
| `6-saturn` | 16 s | A polar hexagon, Cassini-divided rings, and nine moons |
| `7-uranus` | 24 s | A sideways globe, an eccentric Epsilon ring, and seven moons |
| `8-neptune` | 24 s | The Great Dark Spot, bright cloud jets, and five moons, including Triton with a plume |
| `9-solar-system` | 96 s | Eight orbiting planets, solar flares, an asteroid belt, stardust, and four moons |

The 24 fps loops layer slower planet motion over an 8-second cycle for details such as moon blinks and star twinkles. In the Solar System scene, Mercury completes two orbits per loop and each other planet completes one. Luna, Io, Europa, and Titan orbit every 24 seconds. The Sun and asteroid belt each repeat every 48 seconds. The 30 fps intro lasts 5.5 seconds and ends on the opening scene.

## Quick start on Omarchy

Install Python 3.12 or later, `rsvg-convert` (Arch package `librsvg`), and FFmpeg. The renderer uses Python’s standard library. Omarchy’s `owe` handles animated playback.

```bash
git clone https://github.com/iggut/omarchy-jupiter-wallpaper.git
cd omarchy-jupiter-wallpaper

# Render and activate the Solar System in your current theme.
./bin/omarchy-solar build 9-solar-system --theme current --encoder auto
./bin/omarchy-solar install 9-solar-system --theme current --set
owe refresh
```

Use a target from the collection table to build another wallpaper, or use `all` in both commands to add the entire collection to Omarchy’s background picker. Omit `--set` to install without selecting a wallpaper. Add `--still-only` to the build for a static preview or `--dry-run` to the install to see which files will be copied.

Builds default to `${XDG_CACHE_HOME:-~/.cache}/omarchy/solar-wallpapers/<theme>/`. Each full build contains a lossless WebP still, `loops/<target>.mp4`, and `intros/<target>.mp4`. Installation copies these into `${XDG_CONFIG_HOME:-~/.config}/omarchy/backgrounds/<theme>/`. Set a custom build path with `--out-dir` and pass the same path to install with `--src-dir`.

The default encoder is `libx264`. Use `--encoder auto` to try VA-API H.264 on supported hardware with a fallback to `libx264`.

## Preview and change themes

```bash
./bin/omarchy-solar themes
./bin/omarchy-solar preview 6-saturn --theme-sheet
./bin/omarchy-solar preview all --theme catppuccin-latte --collection-sheet
```

`--theme` accepts `current`, a theme name, or a path to `colors.toml`. Previews go into the `previews/` directory under the wallpaper cache unless you specify `--out`.

The optional `theme-set` hook rebuilds wallpapers when you switch themes and prioritizes the active Solar System wallpaper. See the [theming guide](docs/THEMING.md) for setup and configuration.

## Arch package

Download `PKGBUILD`, `omarchy-solar-wallpapers.install`, and `omarchy-solar-wallpapers-0.1.0.tar.gz` from the [GitHub release](https://github.com/iggut/omarchy-jupiter-wallpaper/releases/latest) into the same directory, then run `makepkg -si` there. The recipe verifies the tagged source archive and packages the renderer, CLI, and theme hook. Use `omarchy-solar` in place of `./bin/omarchy-solar` in the examples above. To enable the packaged hook, run:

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
