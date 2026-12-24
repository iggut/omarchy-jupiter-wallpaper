# Style Guide — Omarchy Solar System Wallpapers

Every wallpaper in this repository **must** match the visual craft, motion discipline, and engineering rigor established by the reference Jupiter wallpaper (`outputs/planet.py` / `solar/planets/jupiter.py`).

## 1. Canonical Composition

- **Canvas:** SVG `viewBox="0 0 1920 1080"`, rendered at 4K `width="3840" height="2160"`.
- **Medallion (solo wallpapers):** Centered circular cutout at `(960, 540)` with radius `r = 308`, bordered by a crisp outer ring (`r = 309`, `stroke-width = 4`, color `palette.ink`).
- **Planet framing (solo wallpapers):** Centered near `(960, 743)` with `RADIUS = 222`, tilted subtly by `axial_tilt_deg` so the upper hemisphere rises cleanly into the medallion sky.
- **No Totoro body or ears:** The planet is *purely* the celestial body itself. Personality lives in the floating moon companions' eyes and blinks.
- **Solar System (`9-solar-system`)** uses the full canvas. The sky gradient sweeps behind the planets in two tapered arms, leaving open space at the corners. Reuse the solo planet bodies, their axial tilts and the original moon portraits. Keep the orbits fine enough that the silhouettes and the warm solar corona lead the eye.

## 2. Visual Language

- **Flat-cutout + dry-brush:** Use solid, tapered organic vector ribbons (no dashed cartoon strokes) carved with the `url(#cut)` sky gradient so atmospheric belts read as luminous cutouts layered against `palette.ink`.
- **Hand-drawn surface grammar (`SurfaceMap`):** Rocky planets and moons share `solar/surface.py`: weathered contours, tapered strokes, foreshortened craters/pits near the limb, and irregular patch polygons.
- **Lighting:** Upper-right directional sunlight (`fx ≈ +84, fy ≈ -90` for `RADIUS = 222`). Evening limb falloff shades cleanly into `palette.ink`; moons receive directional `url(#shade)` and a crisp `palette.rim_light` rim arc.
- **Companions:** Floating moons use asymmetric stone silhouettes (or slightly irregular spheres for major worlds), shaded sclera (`url(#eye_gal)`), subtle mineral-tinted irises, primary and secondary catchlights, smooth cosine blink curves, and subtle glancing gazes.
- **Stars:** Small twinkling 4-point diamond glyphs drawn in `palette.ink` pulsing softly with the 8-second fast clock.

## 3. Dual-Clock Animation Cadence

| Clock | Constant | Duration | Frames | What rides on it |
|-------|----------|----------|--------|------------------|
| Slow | `loop_frames` (default `LOOP_FRAMES`) | 16 s / 24 s / 48 s / 96 s | 384 / 576 / 1152 / 2304 @ 24 fps | Atmospheric belts (16 s gas giants, 24 s ice giants), rocky surface rotation (48 s) and the full Solar System scene (96 s) |
| Fast | `FAST_FRAMES` | 8 s | 192 @ 24 fps | Moon bobbing, blinking eyes, plumes, vortices (GRS / Great Dark Spot), solar corona, twinkling stars |
| Intro | `INTRO_FRAMES` | 5.5 s | 165 @ 30 fps | One-shot start animation landing **byte-for-byte** on `scene(0)` |

Rules:
- Every fast motion completes an integer number of cycles in 8 s (`fast_frames = 192`).
- Every slow motion completes an integer number of cycles in `loop_frames`. In `9-solar-system`, the orbital positions and wakes use the 2304-frame clock. Each globe keeps its solo rotation period, the moons orbit every 24 seconds, and the Sun and asteroid belt repeat every 48 seconds.
- Never rely on `% loop_frames` to hide a discontinuous jump — `solar/verify.py` renders **unwrapped** frames at both `fast_frames` and `loop_frames`.

## 4. Adaptive Dark & Light Theming

- **Never hardcode hex colors** inside planet generators. Always read semantic tokens from `ThemePalette` (`solar/theme.py`).
- **Dark themes (`mode = "dark"`):** Deep-space `void == ink`, luminous high-contrast `sky_start → sky_end` medallion gradient.
- **Light themes (`mode = "light"`):** Paper `void = background`, crisp dark `ink` silhouette cutouts, soft pastel medallion gradient clearly separated from `void`.
- **Monochrome themes:** Automatic luminance separation keeps the medallion and bands legible even when saturation is near zero (e.g. `vantablack`, `white`, `solitude`).

## 5. Required Verification Gate

Before promoting any planet from `scaffold` to `production`:
1. `./bin/omarchy-solar verify <stem> --theme catppuccin` passes (unique SVG IDs, unwrapped loop recurrence, dual clock, intro handoff).
2. `./bin/omarchy-solar verify <stem> --theme catppuccin-latte` passes (light-mode sanity).
3. Visual inspection of `--theme-sheet` across `catppuccin`, `tokyo-night`, `gruvbox`, and `catppuccin-latte` confirms contrast, rim lighting, limb foreshortening, and organic contours match Jupiter.
4. Full 4K encode (`build`) passes decoded seam verification (`--video ...`) and frame-0 still matches decoded frame 0 pixel-for-pixel.
