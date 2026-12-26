"""Exercise the installed zero-atlas player through the regular Omarchy wallpaper picker."""
import json
from pathlib import Path
import subprocess
import time

from solar.catalog import list_wallpapers


def status():
    return json.loads(subprocess.check_output(["owe", "render-status"]))


def switch(path):
    subprocess.run(["omarchy-theme-bg-set", path], check=True)


def main():
    current = Path.home() / ".local/state/omarchy/current/background"
    original = current.resolve(strict=True)
    stills = [original.parent / (wp.stem + ".webp") for wp in list_wallpapers()]
    if original not in stills or not (original.parent / "loops/9-solar-system.mp4").exists():
        raise SystemExit("Start on a live solar wallpaper")
    prev = status()
    if prev["paused"] or not prev["ready"]:
        raise SystemExit("Run on a visible playing desktop")
    start = time.monotonic()
    initial = prev["time_pos"]
    try:
        for index in (9, 5, 6, 1, 2, 3, 4, 7, 8, 9):
            target = stills[index - 1]
            if target == current.resolve():
                continue
            switch(target)
            deadline = time.monotonic() + 3.8
            while time.monotonic() < deadline:
                now = status()
                elapsed = time.monotonic() - start
                delta = (now["time_pos"] - initial - elapsed + 48) % 96 - 48
                if not now["ready"] or now["intro"] or abs(delta) > .4 or now["error"]:
                    raise RuntimeError((target.name, delta, now))
                time.sleep(.12)
            if Path(now["path"]).stem != target.stem:
                raise RuntimeError((target, now))
            print(target.stem, f"{now['time_pos']:.3f}", f"clock difference {delta:+.3f}s", flush=True)
    finally:
        if original != current.resolve():
            switch(original)


if __name__ == "__main__":
    main()
