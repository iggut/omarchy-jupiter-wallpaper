# Style Guide — Omarchy Solar System Wallpapers

Every wallpaper in this repository **must** match the visual craft, motion discipline, and engineering rigor established by the reference Jupiter wallpaper (`outputs/planet.py` / `solar/planets/jupiter.py`).

## 1. Canonical Composition

- **Canvas:** SVG `viewBox="0 0 1920 1080"`, rendered at 4K `width="3840" height="2160"`.
- **Medallion (solo wallpapers)** — Center the cutout at `(960, 540)` with radius `308` and a translucent 4-unit `palette.ink` border at radius `309`. Give the rim a narrow highlight facing the Sun and a wider halftone shadow on the opposite side. Keep the dots fixed as the light moves. Leave a clear band of `palette.void` at radii `396..404` between the animated center and the flowing backdrop.
- **Solar compass** — Taper the 72° arc like the orbit trails. Center the faceted Sun marker on the projected sunlight direction at radius `356`, with a small hollow marker directly opposite. Keep the ticks faint and the pole pins aligned to the planet’s displayed axis. Only the rays pulse.
- **Surrounds** — Use the same tapered `wind` brush, sky gradient and orbital tilt as the Solar System. Sweep the dust from lower left to upper right around the compass. Leave the other corners open. Vary the brush edges and tint with each planet, with fine orbital trails crossing the dust.
- **Portrait nebulae** — Bend the overview’s layered gas clouds and dark dust lanes around the compass. Vary the billows on each side. Carry the fine halftones, broken highlights and ink flecks along the same curves as the clouds. Keep the brightest edges fainter than the central portrait and soften shadows on pale skies. Leave the band around the frame clear throughout the intro.
- **Nebula motion** — Let the gas curl along the sweep once every 16 seconds. Move the dark lanes, lit edges and flecks together. Keep star positions and orbit lines fixed. Taper the current near the compass and the top and bottom edges. The six cycles in each 96-second loop should cross the seam at the same speed as the rest of the shot.
- **Starlight** — Keep distant points small and dim. Give the larger stars a soft glow and a faceted center. Reserve the diagonal rays for the brightest stars. Against a bright sky, use ink silhouettes with pale centers. Keep the positions fixed as the rays change length.
- **Stardust** — Follow one edge of each broad brushstroke with a tapered band of halftone dots. Pick out the opposite edge with a fine highlight. Anchor the grain to the stroke as it grows during the intro. Keep narrow wisps clear and leave the planets as the strongest shapes.
- **Orbit lines** — Taper the tracks, moving wakes and portrait arcs to fine points. Give the inner edge a little more ink and let a narrow strip of halftone dots fade along the outer edge. Keep the dot grid stationary as each wake passes through it. The far side of each orbit should be fainter than the near side, with both receding behind the smallest moons.
- **Planet framing** — Center the portraits at (960, 540) using the scales in `solar/orbits.py`. Both views draw the globe outline beneath foreground rings at 78% opacity. Keep it one unit wide in the final viewBox (2 pixels at 4K). Saturn and Uranus use a lighter 0.75-unit edge around the rings. Divide each pen width by the combined placement and camera scale, including during the intro.
- **No Totoro body or ears:** The planet is *purely* the celestial body itself. Personality lives in the orbiting moon companions' eyes and blinks.
- **Solar System (`9-solar-system`)** uses the full canvas. Carry the sky gradient diagonally through overlapping, irregular clouds of gas. Frame the clouds with two sweeping wisps and leave the corners open. Concentrate broken highlights, dust lanes and small clusters of ink toward the ends so the middle stays quiet behind the Sun. Reuse the solo planet bodies, their axial tilts and the original moon portraits. Keep the orbits fine enough that the silhouettes and the warm solar corona lead the eye.

## 2. Visual Language

- **One globe at two scales** — Start with the same continents, belts, vortices and ring divisions in both views. In a portrait, ink the smaller features into their parent surface or cloud flow. Keep the broad shapes legible when the portrait shrinks to overview size. The [collection table](../README.md#collection) links to reference observations for each world.
- **Halftone shading** — In both views, keep the dot grid centered on each globe while the moving day–night boundary reveals it. Use 28% ink opacity inside the shared shadow limit. The portrait tile spans 10 local units. In the overview, compensate for perspective and camera zoom to keep the repeat at 8 pixels at 4K. Keep the atmospheric tint exclusive to portraits and use a narrower, untinted band on airless Mercury.
- **Moon shading** — Use the same 28% halftone at each moon’s own day–night boundary. Keep the repeat at least five pixels at 4K so the smallest moons retain the pattern. Place the dots inside the silhouette, beneath the eclipse shadow. Fade each moon’s own tint into the dark contour under the terrain. Use the same projected surface and ink edge at both scales. Give each moon distinct landmarks that read at overview size, then use finer strokes to show relief up close.
- **Saturn and Uranus rings** — Use the same band edges and shadow geometry in both views. Draw fine stripes in the ring plane so they narrow where they cross the globe. Keep the front arc warm and the rear arc cooler. Clip the glints and halftone dots to the bands, with stronger ink along the moving shadow edge. Follow Epsilon’s changing width when placing highlights.
- **Jupiter and Neptune rings** — Let light scatter through the dust, fading in the planet’s shadow. Keep the bands transparent and omit the outer ink contour. Restrict the fine halftone to Jupiter’s main ring and Neptune’s Adams ring. Split the Adams arcs where the near and far halves meet so each taper stays continuous.
- **Asteroid belt** — Give each fragment a stable chipped silhouette. Rotate its facets, craters, fractures and dot grid together. Use the moon shading curve and 28% halftone, with the bright rim facing the Sun. Choose detail by the rock’s original size so marks stay put as it moves closer. On the smallest fragments, combine shading bands and let the facets carry the shape.
- **Sun** — Keep the disc luminous. Darken it evenly toward the limb and fade the 28% halftone in near the edge. Wrap granules, filaments and sunspot groups around the rotating sphere so they narrow near the limb and disappear on the far side. Draw brief paired flare ribbons within active regions and longer, layered plasma arches above the rim.
- **Flat-cutout + dry-brush:** Use solid, tapered organic vector ribbons (no dashed cartoon strokes) carved with the `url(#cut)` sky gradient so atmospheric belts read as luminous cutouts layered against `palette.ink`.
- **Hand-drawn surface grammar (`SurfaceMap`):** Rocky planets and moons share `solar/surface.py`: weathered contours, tapered strokes, foreshortened craters/pits near the limb, and irregular patch polygons.
- **Lighting** follows the Sun in the group scene and each solo portrait at the same timestamp via the **Unified Shadow Engine** (`solar/lighting.py`). Each globe wraps its smooth Gaussian-feathered extended 3D terminator, exact ray-ellipsoid ring shadows, and distance-calibrated moon transit shadows inside a single isolated opacity group (`<g opacity="{night_op}">`) so overlapping shadows cap cleanly at night darkness with zero double-darkening, zero 8-bit contour banding, and zero backlit donut artifacts. Cast shadows are wrapped in an inverted blurred daylight `<mask>` so they vanish smoothly at the terminator. Saturn’s and Uranus’s rings use `feComposite operator="atop"` soft-penumbra shadow filters (`ring_shadow_filter`) that preserve every band's exact natural opacity, gaps, and fine ringlets while masking specular glints, spokes, and shimmer arcs in shadow. Sunlit crescent rims align strictly to `sun.angle`. All moons use seven feathered bands to shade the sunlit hemisphere and the transition into night. Curved planetary shadows sweep across the terrain and eyes. During totality, dim the plumes and haze and give Earth’s Moon a copper tint.
- **Companions:** Orbiting moons use asymmetric stone silhouettes (or slightly irregular spheres for major worlds), shaded sclera (`url(#eye_gal)`), subtle mineral-tinted irises, primary and secondary catchlights, smooth cosine blink curves, and subtle glancing gazes.
- **Stars:** Small twinkling 4-point diamond glyphs drawn in `palette.ink` pulsing softly with the 8-second fast clock.

## 3. Dual-Clock Animation Cadence

| Clock | Constant | Duration | Frames | What rides on it |
|-------|----------|----------|--------|------------------|
| Full loop | `loop_frames` | 96 s | 2304 @ 24 fps | Daylight and the complete wallpaper |
| Spin | `SPIN_TURNS` | 96 s divided by turns | 2304 divided by turns | Shared longitude and cloud motion |
| Moons | `moon_frames` | 96 s | 2304 @ 24 fps | Independent satellite orbits |
| Fast | `FAST_FRAMES` | 8 s | 192 @ 24 fps | Blinking eyes, plumes, vortices (GRS / Great Dark Spot), solar corona, twinkling stars |
| Intro | `INTRO_FRAMES` | 5.5 s | 165 @ 30 fps | One-shot start animation landing **byte-for-byte** on `scene(0)` |

Rules:
- Open on the turning globe or the Sun. Draw the dust in as the camera recedes and let the camera settle before the intro ends. Keep rotation and orbits moving at loop speed up to the last frame, which must match `scene(0)`.
- Every fast motion completes an integer number of cycles in 8 s (`fast_frames = 192`).
- Every slow motion completes an integer number of cycles in `loop_frames`. In `9-solar-system`, the orbital positions and wakes use the 2304-frame clock. Both views use `surface_frame` to map those 2304 frames to whole turns in each painter’s native `surface_frames` units. Use the same distance-dependent moon periods in both views. The Sun repeats every 48 seconds and the asteroid belt every 96 seconds.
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
