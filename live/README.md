# Live Solar System camera

**Follow a planet from its orbit into a close-up.** This optional player for
OWE 0.2.20 on Omarchy uses the same 96-second clock for all nine wallpapers.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="../docs/previews/live-camera.png">
  <img src="../docs/previews/live-camera.webp" alt="A flight from the Solar System to Earth, then Jupiter, and back." width="100%">
</picture>

The startup intro leads directly into the matching loop when animation is
enabled. The camera tracks the planet in the overview and reveals the surface,
moons and compass in that order. A new selection can reverse a flight at any point.
To visit a different planet, the camera returns through the overview, keeping
only two decoders active until it lands and releases the outgoing one.

## How the sky moves

The 4K videos already contain the drifting nebulae. For compact playback, the
player combines a 1600 × 1600 portrait with two layers from `loops/.solar-portraits/`.
In each `-flow.png`, the left half carries the gas and the right half holds the
stars and fine arcs. The gas drifts through six 16-second cycles per loop.
The shader reads the timestamp of the displayed portrait so a pause
freezes the current and a camera reversal keeps it in time.

Each half loads as a separate 3840 × 2160 texture, so the sky has the same
texture width as the overview. The player uses a flat 4K `-bg.png` if the layered file is
missing, older than the flat image or unreadable. If the portrait video or
flat image is missing or stale, the full 4K loop supplies the entire scene.

## Quick install

Use **OWE 0.2.20** with animations enabled. During a flight the player decodes a
**4K H.264** overview and one **1600 × 1600 HEVC** portrait together.
Hardware decoding is recommended. The Catppuccin release includes the finished
videos, so you can use it without a hardware encoder.

Allow **12 GB free** for the installer, downloads, extraction and installed files.
Back up custom wallpapers with matching names in
`~/.config/omarchy/backgrounds/catppuccin/` first. For a fresh installation or
an upgrade from v0.2.0, run these commands as your desktop user.

```bash
owe --version
sudo pacman -S --needed base-devel git meson ninja python librsvg ffmpeg mpv curl
git clone --depth 1 --branch v0.3.0 https://github.com/iggut/omarchy-jupiter-wallpaper.git solar-v0.3.0
cd solar-v0.3.0
./live/setup install
```

If you already have the v0.3.0 checkout or extracted the [small installer](https://github.com/iggut/omarchy-jupiter-wallpaper/releases/download/v0.3.0/omarchy-solar-live-0.3.0.tar.gz), run the last command from its root. With the [Arch package](../README.md#arch-package), use `omarchy-solar-live install` instead.

Setup checks the OWE version, compiles the player from pinned source and verifies the downloads against `live/media.sha256`. It replaces matching Catppuccin files, installs the player in `~/.local/lib/omarchy-solar/` and restarts your user’s `owed.service` with the `owed.service.d/solar-camera.conf` override. Your system binaries, current theme and selected wallpaper stay in place.

Choose **Catppuccin** in Omarchy and select **9-solar-system**. Give the player about 15 seconds after restarting. Select a planet, then another. Run `owe render-status` twice and check for `ready: true` and advancing `time_pos`. The first selection starts a new clock. Later switches share that clock until you leave the set or restart the service.

## Release downloads

| Command | Files | Download |
| --- | --- | ---: |
| `./live/setup wallpapers` | Nine 4K stills, nine intros and nine loops | 2.94 GB |
| `./live/setup install` | All of the above, eight compact videos and sixteen sky images | 3.66 GB |

Both commands fetch `catppuccin-inner.tar`, `catppuccin-outer.tar` and `catppuccin-overview.tar`. Live setup also fetches `catppuccin-live.tar`.

For manual downloads, place the relevant [release archives](https://github.com/iggut/omarchy-jupiter-wallpaper/releases/tag/v0.3.0) in `${XDG_CACHE_HOME:-~/.cache}/omarchy/solar-release/v0.3.0/` and run setup. You can reclaim the cached archives after installation. Building the player still needs network access to fetch OWE.

## Custom themes

Render and install all nine loops from this checkout. The player needs OWE 0.2.20
with animations enabled. Install the dependencies above, then run these commands
from the repository root. Setup builds a private player, prepares compact portrait
streams and both sky images, and restarts your user’s `owed.service`.

```bash
./bin/omarchy-solar build all --theme current --encoder auto
./bin/omarchy-solar install all --theme current
./live/setup build /dev/dri/renderD128
```

Choose another device from `/dev/dri/renderD*` if needed. Themes containing `loops/9-solar-system.mp4` automatically enable the live camera. Other themes use ordinary playback.

## Troubleshooting and removal

- If the OWE version differs or playback stutters during flights, use `./live/setup wallpapers` for ordinary 4K playback. Run `./live/setup disable` first if the live player was previously enabled.
- If playback fails, check `journalctl --user -u owed -n 40`. The launcher falls back to the distribution player after an OWE version change.
- To test the live camera from a checkout, start on a visible playing solar wallpaper and run `PYTHONPATH=. python live/check.py`. It cycles through the picker and returns to your original choice.
- To replay just the selected wallpaper’s intro, run `PYTHONPATH=. python live/check.py --intro`. It checks that playback continues directly into the matching loop while the renderer stays ready.
- Run `./live/setup disable` to remove just the service override and restart OWE. The wallpapers remain installed. The `.solar-portraits/` portraits and private binaries can then be removed.
