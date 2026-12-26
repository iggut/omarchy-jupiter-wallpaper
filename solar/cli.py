"""Command-line interface for building, previewing, verifying, and installing wallpapers."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__
from .catalog import list_wallpapers, resolve_targets
from .encode import (
    ENCODERS,
    build_contact_sheet,
    build_intro_mp4,
    build_loop_mp4,
    build_preview_png,
    build_still_only_webp,
    extract_still_webp,
    rasterize_svg,
)
from .install import detect_active_solar_stem, expected_hash, install_wallpapers
from .paths import (
    REPO_ROOT,
    default_build_dir,
    default_preview_dir,
    is_system_install,
    resolve_hook_path,
)
from .theme import list_themes, load_theme
from .verify import verify_wallpaper

DEFAULT_THEME_SHEET = ("catppuccin", "tokyo-night", "gruvbox", "catppuccin-latte")


def _cmd_list(args: argparse.Namespace) -> int:
  wps = resolve_targets(args.targets)
  if args.exclude:
    excluded = {tok.strip() for tok in args.exclude.split(",") if tok.strip()}
    wps = [wp for wp in wps if wp.stem not in excluded and wp.slug not in excluded]
  if args.stems_only:
    for wp in wps:
      print(wp.stem)
    return 0
  print(f"{'STEM':<16} {'STATUS':<11} {'TITLE':<13} SUBTITLE")
  for wp in wps:
    print(f"{wp.stem:<16} {wp.status:<11} {wp.title:<13} {wp.subtitle}")
  return 0


def _cmd_themes(_args: argparse.Namespace) -> int:
  for slug in list_themes():
    pal = load_theme(slug)
    print(f"{slug:<20} mode={pal.mode:<5} void={pal.void} ink={pal.ink} sky={pal.sky_start}->{pal.sky_end}")
  return 0


def _cmd_theme_hash(args: argparse.Namespace) -> int:
  pal = load_theme(args.theme)
  marker = expected_hash(pal)
  if args.with_slug:
    print(f"{pal.slug}\t{marker}")
  else:
    print(marker)
  return 0


def _cmd_active_stem(args: argparse.Namespace) -> int:
  valid = {wp.stem for wp in resolve_targets(args.targets)}
  stem = detect_active_solar_stem(valid_stems=valid)
  if stem:
    print(stem)
  return 0


def _cmd_preview(args: argparse.Namespace) -> int:
  out_dir = default_preview_dir()
  if args.theme_sheet:
    wps = resolve_targets(args.target)
    wp = wps[0]
    theme_specs = [t.strip() for t in args.themes.split(",") if t.strip()]
    pngs: list[bytes] = []
    for spec in theme_specs:
      pal = load_theme(spec)
      pngs.append(rasterize_svg(wp.scene(args.frame, pal), width=args.width))
    out = Path(args.out) if args.out else (out_dir / f"{wp.stem}-themes.png")
    cols = 2 if len(theme_specs) <= 4 else 3
    build_contact_sheet(pngs, out, cols=cols, tile_width=args.tile_width)
    print(f"Wrote theme sheet ({', '.join(theme_specs)}): {out}")
    return 0

  if args.collection_sheet:
    pal = load_theme(args.theme)
    wps = list_wallpapers() if args.target == "all" else resolve_targets(args.target)
    pngs = [rasterize_svg(wp.scene(args.frame, pal), width=args.width) for wp in wps]
    out = Path(args.out) if args.out else (out_dir / f"collection-{pal.slug}.png")
    cols = 3 if len(wps) >= 5 else max(1, len(wps))
    build_contact_sheet(pngs, out, cols=cols, tile_width=args.tile_width)
    print(f"Wrote collection sheet ({len(wps)} wallpapers, {pal.slug}): {out}")
    return 0

  pal = load_theme(args.theme)
  wps = resolve_targets(args.target)
  for wp in wps:
    out = Path(args.out) if (args.out and len(wps) == 1) else (out_dir / f"{wp.stem}-{pal.slug}.png")
    build_preview_png(wp, pal, out, frame=args.frame, width=args.width)
    print(f"Wrote preview: {out}")
  return 0


def _cmd_build(args: argparse.Namespace) -> int:
  pal = load_theme(args.theme)
  out_dir = Path(args.out_dir) if args.out_dir else default_build_dir(pal.slug)
  wps = resolve_targets(args.target)
  for wp in wps:
    if args.svg_only:
      svg_path = out_dir / "svg" / f"{wp.stem}.svg"
      svg_path.parent.mkdir(parents=True, exist_ok=True)
      svg_path.write_bytes(wp.scene(0, pal))
      print(f"Wrote SVG: {svg_path}")
      continue
    if args.still_only:
      webp = out_dir / f"{wp.stem}.webp"
      build_still_only_webp(wp, pal, webp)
      print(f"Wrote still: {webp}")
      continue
    mp4 = out_dir / "loops" / f"{wp.stem}.mp4"
    portrait_out = (
        None
        if (args.no_portraits or wp.slug == "solar-system")
        else (out_dir / "loops" / ".solar-portraits" / f"{wp.stem}.mp4")
    )
    build_loop_mp4(
        wp,
        pal,
        mp4,
        workers=args.workers,
        encoder=args.encoder,
        vaapi_device=args.vaapi_device,
        portrait_out=portrait_out,
    )
    webp = out_dir / f"{wp.stem}.webp"
    extract_still_webp(mp4, webp)
    if portrait_out is not None and portrait_out.is_file():
      print(f"Wrote loop + portrait + still: {mp4}, {portrait_out}, {webp}")
    else:
      print(f"Wrote loop + still: {mp4}, {webp}")
    if not args.no_intro:
      intro = out_dir / "intros" / f"{wp.stem}.mp4"
      build_intro_mp4(
          wp,
          pal,
          intro,
          workers=args.workers,
          encoder=args.encoder,
          vaapi_device=args.vaapi_device,
      )
      print(f"Wrote intro: {intro}")
  return 0


def _cmd_verify(args: argparse.Namespace) -> int:
  pal = load_theme(args.theme)
  wps = resolve_targets(args.target)
  for wp in wps:
    video = Path(args.video) if args.video else None
    if video is not None and len(wps) != 1:
      raise SystemExit("--video can only be used with a single wallpaper target")
    res = verify_wallpaper(wp, pal, raster_width=args.raster_width, video_path=video)
    print(f"PASS {res['stem']} ({res['theme']}): ids={res['unique_ids']} loop={res['unwrapped_loop']} dual_clock={res['dual_clock']} intro={res['intro_handoff']}")
  return 0


def _cmd_install(args: argparse.Namespace) -> int:
  pal = load_theme(args.theme)
  src_dir = Path(args.src_dir) if args.src_dir else default_build_dir(pal.slug)
  wps = resolve_targets(args.target)
  actions = install_wallpapers(
      wps,
      pal,
      src_dir,
      dest_root=Path(args.dest_dir) if args.dest_dir else None,
      set_active=args.set_active,
      write_hash=not args.no_hash,
      refresh_cache=not args.no_cache,
      dry_run=args.dry_run,
  )
  prefix = "[dry-run] " if args.dry_run else ""
  for act in actions:
    print(f"{prefix}{act}")
  return 0


def _cmd_hook_info(_args: argparse.Namespace) -> int:
  hook = resolve_hook_path()
  print(f"Hook script: {hook}")
  print("To enable automatic re-theming on Omarchy theme switches:")
  if is_system_install():
    print(f"  omarchy hook install theme-set {hook}")
    print("Optional config: ${XDG_CONFIG_HOME:-~/.config}/omarchy/solar-wallpapers.conf")
  else:
    print("  mkdir -p \"${XDG_CONFIG_HOME:-$HOME/.config}/omarchy\"")
    print(
        f"  echo 'OMARCHY_SOLAR_REPO=\"{REPO_ROOT}\"' > "
        "\"${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/solar-wallpapers.conf\""
    )
    print(f"  omarchy hook install theme-set {hook}")
  return 0


def build_parser() -> argparse.ArgumentParser:
  parser = argparse.ArgumentParser(
      prog="omarchy-solar",
      description="Build, preview, verify, and install Omarchy-themable Solar System wallpapers.",
  )
  parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
  sub = parser.add_subparsers(dest="command", required=True)

  p_list = sub.add_parser("list", help="List wallpapers in the collection")
  p_list.add_argument("--targets", default="all", help="Comma-separated targets or 'all'")
  p_list.add_argument("--stems-only", action="store_true", help="Print one stem per line")
  p_list.add_argument("--exclude", default="", help="Comma-separated stems/slugs to omit")
  p_list.set_defaults(func=_cmd_list)

  sub.add_parser("themes", help="List detected Omarchy themes and resolved key colors").set_defaults(func=_cmd_themes)
  sub.add_parser("hook-info", help="Show instructions to install the Omarchy theme-set hook").set_defaults(func=_cmd_hook_info)

  p_hash = sub.add_parser("theme-hash", help="Print the expected version+palette hash for a theme")
  p_hash.add_argument("--theme", default="current", help="Theme slug, 'current', or path to colors.toml")
  p_hash.add_argument("--with-slug", action="store_true", help="Output '<slug>\\t<hash>'")
  p_hash.set_defaults(func=_cmd_theme_hash)

  p_active = sub.add_parser("active-stem", help="Print the active Omarchy background stem if it is a solar wallpaper")
  p_active.add_argument("--targets", default="all", help="Limit matches to these targets")
  p_active.set_defaults(func=_cmd_active_stem)

  p_prev = sub.add_parser("preview", help="Render PNG previews, theme comparison sheets, or 3x3 collection sheets")
  p_prev.add_argument("target", help="Wallpaper slug/stem/index, comma list, or 'all'")
  p_prev.add_argument("--theme", default="current", help="Theme slug, 'current', or path to colors.toml")
  p_prev.add_argument("--frame", type=float, default=0.0, help="Frame index to render")
  p_prev.add_argument("--width", type=int, default=1920, help="Output raster width (default: 1920)")
  p_prev.add_argument("--tile-width", type=int, default=640, help="Tile width for contact sheets")
  p_prev.add_argument("--out", help="Output PNG path")
  p_prev.add_argument("--theme-sheet", action="store_true", help="Tile one wallpaper across multiple themes")
  p_prev.add_argument("--themes", default=",".join(DEFAULT_THEME_SHEET), help="Comma-separated themes for --theme-sheet")
  p_prev.add_argument("--collection-sheet", action="store_true", help="Tile wallpapers into a collection grid")
  p_prev.set_defaults(func=_cmd_preview)

  p_build = sub.add_parser("build", help="Build 4K lossless stills, MP4 loops, and start intros")
  p_build.add_argument("target", help="Wallpaper slug/stem/index, comma list, or 'all'")
  p_build.add_argument("--theme", default="current", help="Theme slug, 'current', or path to colors.toml")
  p_build.add_argument(
      "--out-dir",
      help="Destination directory (default: ${XDG_CACHE_HOME:-~/.cache}/omarchy/solar-wallpapers/<theme>)",
  )
  p_build.add_argument("--still-only", action="store_true", help="Fast path: build only lossless WebP stills")
  p_build.add_argument("--svg-only", action="store_true", help="Emit raw SVG frame 0 only")
  p_build.add_argument("--no-intro", action="store_true", help="Skip 30fps intro MP4 generation")
  p_build.add_argument("--no-portraits", action="store_true", help="Skip 1600x1600 live camera portrait generation")
  p_build.add_argument(
      "--workers",
      type=int,
      default=min(12, os.cpu_count() or 6),
      help="Parallel librsvg/Cairo worker processes",
  )
  p_build.add_argument(
      "--encoder",
      choices=ENCODERS,
      default="x264",
      help="H.264 encoder backend: x264 (archival default), vaapi (hardware), or auto",
  )
  p_build.add_argument(
      "--vaapi-device",
      default=None,
      help="Optional explicit /dev/dri/renderD* device for VA-API encoding",
  )
  p_build.set_defaults(func=_cmd_build)

  p_ver = sub.add_parser("verify", help="Verify SVG IDs, unwrapped loop recurrence, dual clock, and intro handoff")
  p_ver.add_argument("target", help="Wallpaper slug/stem/index, comma list, or 'all'")
  p_ver.add_argument("--theme", default="current", help="Theme slug, 'current', or path to colors.toml")
  p_ver.add_argument("--video", help="Optional encoded MP4 loop path to check seam continuity")
  p_ver.add_argument("--raster-width", type=int, default=None, help="Optional width for faster verification rasterization")
  p_ver.set_defaults(func=_cmd_verify)

  p_inst = sub.add_parser("install", help="Install built wallpapers into ${XDG_CONFIG_HOME:-~/.config}/omarchy/backgrounds/<theme>/")
  p_inst.add_argument("target", help="Wallpaper slug/stem/index, comma list, or 'all'")
  p_inst.add_argument("--theme", default="current", help="Theme slug, 'current', or path to colors.toml")
  p_inst.add_argument(
      "--src-dir",
      help="Source build directory (default: ${XDG_CACHE_HOME:-~/.cache}/omarchy/solar-wallpapers/<theme>)",
  )
  p_inst.add_argument("--dest-dir", help="Override destination directory")
  p_inst.add_argument("--set", dest="set_active", action="store_true", help="Set the first installed wallpaper active")
  p_inst.add_argument("--no-hash", action="store_true", help="Skip writing .solar-theme-hash (for partial phased installs)")
  p_inst.add_argument("--no-cache", action="store_true", help="Skip running 'omarchy theme bg cache'")
  p_inst.add_argument("--dry-run", action="store_true", help="Print actions without writing any files")
  p_inst.set_defaults(func=_cmd_install)

  return parser


def main(argv: list[str] | None = None) -> int:
  parser = build_parser()
  args = parser.parse_args(argv)
  return int(args.func(args))


if __name__ == "__main__":
  sys.exit(main())
