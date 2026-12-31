"""Exercise the installed zero-atlas player through the regular Omarchy wallpaper picker."""
import argparse
import json
from pathlib import Path
import subprocess
import time

from solar.base import INTRO_FPS, INTRO_FRAMES
from solar.catalog import list_wallpapers


def status():
    return json.loads(subprocess.check_output(["owe", "render-status"]))


def switch(path):
    subprocess.run(["omarchy-theme-bg-set", path], check=True)


def check_intro(still):
    """Replay one intro and watch for a return to a still or a decoder gap."""
    intro = still.parent / "intros" / still.with_suffix(".mp4").name
    loop = still.parent / "loops" / intro.name
    duration = INTRO_FRAMES / INTRO_FPS
    last = None
    # --hold asks for the startup path even when the live camera is active.
    # On a running desktop the daemon releases the first frame itself.
    with subprocess.Popen(["owe", "intro", "--start", "still", "--hold", intro]) as player:
        deadline = time.monotonic() + duration + 4
        while time.monotonic() < deadline:
            now = status()
            if last is None and now.get("intro") and now["time_pos"] >= duration - .10:
                last = time.monotonic()
            if last is not None:
                if not now["ready"] or not now["has_video"] or now["has_transition"] or now["error"]:
                    raise RuntimeError(("Intro handoff interrupted", now))
                if not now["intro"]:
                    gap = time.monotonic() - last
                    if Path(now["path"]) != loop or not 0 <= now["time_pos"] < .25 or gap > .25:
                        raise RuntimeError(("Unexpected loop start", gap, now))
                    if player.wait(timeout=2):
                        raise RuntimeError("Intro command failed")
                    print(f"{still.stem} continued into the loop with the renderer ready")
                    return
            if player.poll() not in (None, 0):
                break
            time.sleep(.025)
        raise RuntimeError(("Did not observe intro handoff", now))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intro", action="store_true", help="Only replay and check the selected startup intro")
    args = parser.parse_args()
    current = Path.home() / ".local/state/omarchy/current/background"
    original = current.resolve(strict=True)
    stills = [original.parent / (wp.stem + ".webp") for wp in list_wallpapers()]
    if original not in stills or not (original.parent / "loops/9-solar-system.mp4").exists():
        raise SystemExit("Start on a live solar wallpaper")
    prev = status()
    if prev["paused"] or not prev["ready"]:
        raise SystemExit("Run on a visible playing desktop")
    if args.intro:
        if not prev["has_video"] or prev.get("intro"):
            raise SystemExit("Wait for the selected solar loop to start")
        check_intro(original)
        return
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
