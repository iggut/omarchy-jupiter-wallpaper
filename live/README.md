# Live Solar System camera

This optional user service extension targets OWE 0.2.20 on Omarchy. Instead of
packing all nine views into a giant `6400×3840` atlas video, it uses a
**zero-atlas, 2-slot VSync-rate camera** that plays `9-solar-system.mp4` on the
overview and compact `1600×1600` HEVC streams + static 4K outer backdrops
(`-bg.png`) in `loops/.solar-portraits/` for solo planet portraits (falling back
to the full 4K loops when absent). On a switch, the camera pre-warms the
destination stream asynchronously at the shared 96-second solar clock, swaps
cleanly with a continuous planet-to-planet swoop, multi-plane observatory
parallax on the paper-cut nebula curtains and outer astrolabe, early in-globe
detail sharpening, and 5-tap Catmull-Rom + 1-bit IGN dithering, then frees the
outgoing decoder and unused FBOs immediately on landing.

Measured on AMD Radeon RX 7900 XTX (`Catppuccin`):
- Steady-state **5-jupiter**: **233.3 MiB** total GPU (`211.3 MiB` VRAM + `22.0 MiB` GTT, **−84%** vs `1,422 MiB` atlas), **3.80%** CPU (**−58%** vs `9.1%`).
- Steady-state **9-solar-system**: **524.5 MiB** total GPU (`500.5 MiB` VRAM + `24.0 MiB` GTT, **−63%**), **3.60%** CPU (**−60%**).
- Disk per theme: **1.3 GB** (**−530 MB** vs `1.83 GB` atlas collection).

## Quick install

From a v0.2.0 checkout run `./live/setup install` as your desktop user. For the Arch package use `omarchy-solar-live install` anywhere. Replace `./live/setup` in the commands below with `omarchy-solar-live` for that package.

```bash
owe --version
sudo pacman -S --needed base-devel git meson ninja python librsvg ffmpeg curl
./live/setup install
```

Use OWE 0.2.20 on Omarchy with animations enabled. The setup script checks the version, builds the pinned OWE source under your cache directory, checks the Catppuccin downloads against `live/media.sha256`, and tests VA-API decoding. It installs a private player in `~/.local/lib/omarchy-solar/` and a user service drop-in named `owed.service.d/solar-camera.conf`. Your system binaries stay untouched. The normal startup intro can still play when entering from outside the collection.

The downloads total 1.9 GB. Allow 6 GB of free space. Back up any custom files using the same names under `~/.config/omarchy/backgrounds/catppuccin/` before installing. Setup replaces those files. After installation you can reclaim the download cache at `${XDG_CACHE_HOME:-~/.cache}/omarchy/solar-release/v0.2.0/`.

Select the Catppuccin theme and pick **9-solar-system**. Give the player about 15 seconds after restarting. Select a planet, then another. Run `owe render-status` to check for `ready: true`, `hwdec: vaapi` and advancing `time_pos`. The first selection starts a new clock. Later switches share that clock until you leave the set or restart the service.

## Custom themes

Render and install all nine current-theme loops first (full builds write `loops/.solar-portraits/` automatically in a single pass). `./live/setup build` builds compact `1600×1600` portrait streams via `live/portraits.py` for pre-existing 4K loops and enables the patched player.

```bash
./bin/omarchy-solar build all --theme current --encoder auto
./bin/omarchy-solar install all --theme current
./live/setup build /dev/dri/renderD128
```

Use `omarchy-solar` for the first two commands with the Arch package. Choose another device from `/dev/dri/renderD*` if needed. Themes containing `loops/9-solar-system.mp4` automatically enable the zero-atlas live camera; themes without it use ordinary playback.

## Troubleshooting and removal

- If the player version differs or the GPU cannot decode the large HEVC frame, use `./live/setup wallpapers` for the ordinary Catppuccin collection. Run `./live/setup disable` first if the live player was previously enabled.
- If playback fails, check `journalctl --user -u owed -n 40`. The launcher falls back to the distribution player after an OWE version change.
- To test the live camera from a checkout, start on a visible playing solar wallpaper and run `PYTHONPATH=. python live/check.py`. It cycles through the picker and returns to your original choice.
- Run `./live/setup disable` to remove just the service override and restart OWE. The wallpapers remain installed. The hidden atlas and private binaries can then be removed.
