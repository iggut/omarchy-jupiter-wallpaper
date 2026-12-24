# Live Solar System camera

This optional user service extension targets OWE 0.2.20 on Omarchy. It keeps
one silent 96-second HEVC video open for all nine wallpapers in a theme.
A frame contains the original 3840×2160 overview and eight 1280×1280
portrait crops. The GPU samples one view or blends the two along a camera
path anchored to the moving planet. Switching portraits first pulls back
to the shared overview. A selection during a flight updates the destination.

## Build and enable

Use a clean checkout of the specified upstream release. The build patches
that checkout and compiles the renderer and daemon with Meson and Ninja.
It requires OWE's build dependencies, Python, uv, Git, FFmpeg and VA-API.
The encoder and desktop decoder must support 6400×3840 HEVC at 24 fps.
Run from this repository after installing all nine matching loops.

```sh
src=$(mktemp -d)
git clone --depth 1 --branch v0.2.20 https://github.com/omacom/owe.git "$src"
live/build "$src"
loops="$HOME/.config/omarchy/backgrounds/catppuccin/loops"
PYTHONPATH=. python live/atlas.py "$loops" /dev/dri/renderD128
live/enable "$src/build"
```

Change the theme folder and encoder device as needed. The atlas is hidden
inside the loops folder. Rebuild it after replacing any of the videos and
restart `owed.service` with `systemctl --user restart owed.service`.
The individual files remain available as ordinary standalone wallpapers.
Other themes without an atlas use the standard player. Startup and entry from
outside the set can still play the normal intro. A restart begins a new clock.

To test, start on a visible playing solar wallpaper and run
`PYTHONPATH=. python live/check.py`. It switches through all nine choices
using Omarchy and restores the original selection. Use `owe render-status`
to inspect hardware decoding and playback time.

## Disable

The override applies to the current user. The launcher uses the system
daemon when the installed OWE version changes. To restore the packaged
service, remove only this drop-in and restart it.

```sh
rm "$HOME/.config/systemd/user/owed.service.d/solar-camera.conf"
systemctl --user daemon-reload
systemctl --user restart owed.service
```

The optional atlas and the private binaries under
`~/.local/lib/omarchy-solar/` can then be removed.
