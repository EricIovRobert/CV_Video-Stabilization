"""Usage: python trim_clip.py data/clip.MOV --start 95 [--end 265]
Keeps frames start..end-1 at full resolution and writes data/<clip>-trimmed.mp4. The original stays."""
import argparse
import itertools
import os

from stab.video import read_frames, video_info, write_video

parser = argparse.ArgumentParser()
parser.add_argument("video_path")
parser.add_argument("--start", type=int, required=True, help="first frame kept")
parser.add_argument("--end", type=int, default=None, help="first frame dropped; default: end of clip")
arguments = parser.parse_args()

info = video_info(arguments.video_path)
clip_name = os.path.splitext(os.path.basename(arguments.video_path))[0]
output_path = os.path.join(os.path.dirname(arguments.video_path), f"{clip_name}-trimmed.mp4")

# max_width = original width: no downscaling
all_frames = read_frames(arguments.video_path, max_width=info["width"])
kept_frames = itertools.islice(all_frames, arguments.start, arguments.end)
write_video(output_path, kept_frames, info["fps"])

print(f"{clip_name}: kept frames {arguments.start} to {arguments.end or info['n_frames']}")
print("saved", output_path)
