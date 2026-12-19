# Omarchy Jupiter Wallpaper

Procedural Catppuccin-styled 4K Jupiter animated wallpaper, still, and start intro for [Omarchy](https://omarchy.org).

![Jupiter and Galilean moons preview](outputs/detail.png)

## Features

- **Jupiter:** The atmosphere completes one cycle in 16 seconds while the moons and Red Spot repeat every 8 seconds. Eight continuous cloud belts turn at different speeds, foreshorten at the limb, and curl back into themselves. Inside the Great Red Spot, maroon and peach currents fold into a central swirl that turns once every eight seconds. Two unequal folds draw passing clouds into the sides of the storm.
- **Galilean moons** — Hand-drawn terrain turns with each moon. The landmarks are stylized and arranged for legibility at wallpaper size. Their positions and scale are illustrative.
  - **Io** — Sulfur plains, dark volcanic floors, an animated plume and the [red deposit around Pele](https://science.nasa.gov/image-article/apod-1996-december-05-ios-giant-volcano-pele/).
  - **Europa** — [Paired ridges](https://science.nasa.gov/science-research/double-ridges-dark-spots-and-smooth-icy-plains-on-europa/), branching fractures, scalloped cracks and displaced ice blocks.
  - **Ganymede** — [Grooved ice and older dark terrain](https://science.nasa.gov/jupiter/jupiter-moons/ganymede/facts/), an irregular frost cap and bright impact rays.
  - **Callisto** — [Broken rings around Valhalla](https://science.nasa.gov/photojournal/concentric-rings-surrounding-valhalla/), a smaller Asgard basin and 38 crater markings.
- **Nine smaller moons:** Each has one muted mineral tint and a hand-drawn landmark, from a chipped gold deposit to a scalloped frost cap. Their surface markings rock with the moon while each keeps its own gaze and blink timing.
- **Start Animation:** 30 fps, 165-frame (5.5 s) one-shot intro matching stock Omarchy intros, flowing seamlessly into the 24 fps, 384-frame (16 s) loop.

## Files

- `outputs/planet.py` — SVG scene generator and 4K loop/still builder (`python3 planet.py build`)
- `outputs/intro.py` — 4K 30 fps start animation builder (`python3 intro.py`)
- `outputs/check_loop.py` — After both builds, run `python3 outputs/check_loop.py` from the repo root. It compares unwrapped renders one cycle apart, checks the intro handoff, and measures the decoded eye and collar separately across the midpoint and the seam. The build and checks use Python 3, rsvg-convert and FFmpeg.
- `outputs/planet.svg` — Editable 4K vector frame
- `outputs/5-jupiter.webp` — 4K lossless still
- `outputs/5-jupiter.mp4` — 4K 24 fps seamless 16-second loop
- `outputs/5-jupiter-intro.mp4` — 4K 30 fps 5.5-second start intro

## Install (Omarchy)

```bash
mkdir -p ~/.config/omarchy/backgrounds/catppuccin/{loops,intros}
cp outputs/5-jupiter.webp ~/.config/omarchy/backgrounds/catppuccin/
cp outputs/5-jupiter.mp4 ~/.config/omarchy/backgrounds/catppuccin/loops/
cp outputs/5-jupiter-intro.mp4 ~/.config/omarchy/backgrounds/catppuccin/intros/5-jupiter.mp4
omarchy theme bg cache
omarchy theme bg set ~/.config/omarchy/backgrounds/catppuccin/5-jupiter.webp
```
