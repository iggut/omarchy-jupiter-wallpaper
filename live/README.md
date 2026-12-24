# Live Solar System camera

This optional user service extension targets OWE 0.2.20 on Omarchy. It keeps
one silent 96-second HEVC video open for all nine wallpapers in a theme.
A frame contains the original 3840×2160 overview and eight 1280×1280
portrait crops. The GPU samples one view or blends the two along a camera
path anchored to the moving planet. Switching portraits first pulls back
to the shared overview. A selection during a flight updates the destination.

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

Render and install all nine current-theme loops first. Packing them requires VA-API hardware capable of encoding and decoding 6400 × 3840 HEVC at 24 fps. A prebuilt install only needs decoding.

```bash
./bin/omarchy-solar build all --theme current --encoder auto
./bin/omarchy-solar install all --theme current
./live/setup build /dev/dri/renderD128
```

Use `omarchy-solar` for the first two commands with the Arch package. Choose another device from `/dev/dri/renderD*` if needed. Re-run the last step after changing the theme’s videos. The theme hook builds individual files only. Themes without a matching hidden `loops/.solar-atlas.mp4` use ordinary playback.

## Troubleshooting and removal

- If the player version differs or the GPU cannot decode the large HEVC frame, use `./live/setup wallpapers` for the ordinary Catppuccin collection. Run `./live/setup disable` first if the live player was previously enabled.
- If playback fails, check `journalctl --user -u owed -n 40`. The launcher falls back to the distribution player after an OWE version change.
- To test the live camera from a checkout, start on a visible playing solar wallpaper and run `PYTHONPATH=. python live/check.py`. It cycles through the picker and returns to your original choice.
- Run `./live/setup disable` to remove just the service override and restart OWE. The wallpapers remain installed. The hidden atlas and private binaries can then be removed.
