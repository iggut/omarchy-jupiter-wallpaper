# Omarchy Jupiter Wallpaper

Procedural Catppuccin-styled 4K Jupiter animated wallpaper, still, and start intro for [Omarchy](https://omarchy.org).

![Jupiter and Galilean moons preview](outputs/detail.png)

## Features

- **Jupiter:** Stationary planet silhouette with wavy cutout belts and a layered, differentially rotating Great Red Spot vortex with turbulent wake eddies and festoons.
- **Galilean Moons:** Sphere-projected surface details with periodic libration, world-fixed upper-right rim lighting, and radial shading:
  - **Io** — sulfur patches, Pele, Loki Patera, Prometheus, hotspots, and an animated erupting plume.
  - **Europa** — double-ridge lineae, cyan fractures, cycloid chain, Conamara Chaos, and Pwyll ray crater.
  - **Ganymede** — cross-cutting grooved sulci, polar frost hood, and Osiris ray crater.
  - **Callisto** — Valhalla and Asgard multi-ring basins plus 38 shaded craters.
- **Start Animation:** 30 fps, 165-frame (5.5 s) one-shot intro matching stock Omarchy intros, flowing seamlessly into the 24 fps, 192-frame (8 s) loop.

## Files

- `outputs/planet.py` — SVG scene generator and 4K loop/still builder (`python3 planet.py build`)
- `outputs/intro.py` — 4K 30 fps start animation builder (`python3 intro.py`)
- `outputs/planet.svg` — Editable 4K vector frame
- `outputs/5-jupiter.webp` — 4K lossless still
- `outputs/5-jupiter.mp4` — 4K 24 fps seamless 8-second loop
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
