"""Build one synchronized HEVC texture for the live OWE camera."""
import json
import subprocess
import sys
from pathlib import Path

from solar.catalog import list_wallpapers
from solar.geometry import SYSTEM_FRAMES
from solar.base import FPS


def build(folder, device):
    videos = [folder / (wp.stem + ".mp4") for wp in list_wallpapers()]
    output = folder / ".solar-atlas.mp4"
    temp = output.with_suffix(".tmp.mp4")
    cmd = ["ffmpeg", "-y", "-v", "warning", "-vaapi_device", device]
    filters = []
    for i, video in enumerate(videos):
        info = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_streams", "-of", "json", video
        ]))["streams"][0]
        if (info["width"], info["height"], int(info["nb_frames"]), info["avg_frame_rate"]) != (
                3840, 2160, SYSTEM_FRAMES, f"{FPS}/1"):
            raise ValueError(f"Need a matching 4K solar loop for {video}")
        cmd += ["-threads", "2", "-i", video]
        if i < 8:
            filters.append(f"[{i}:v]crop=1280:1280:1280:440[p{i}]")
    layout = "|".join(f"{3840+i%2*1280}_{i//2*1280}" for i in range(6)) + "|0_2160|1280_2160"
    filters.append("".join(f"[p{i}]" for i in range(8)) +
                   f"[8:v]xstack=inputs=9:layout={layout}|0_0:fill=black,format=nv12,hwupload")
    cmd += ["-filter_complex", ";".join(filters), "-an", "-c:v", "hevc_vaapi",
            "-qp", "12", "-g", "96", "-bf", "0", "-colorspace", "smpte170m",
            "-color_primaries", "smpte170m", "-color_trc", "smpte170m", "-color_range", "tv", str(temp)]
    subprocess.run(cmd, check=True)
    temp.replace(output)


if __name__ == "__main__":
    build(Path(sys.argv[1]), sys.argv[2])
