"""Usage: python stabilize.py data/clip.mov --filter fft_lowpass --cutoff-hz 1.0
Writes the stabilized video and a side-by-side comparison to output/4_stabilized_video/."""
import argparse
import os

from stab.filters import FILTERS
from stab.pipeline import side_by_side, stabilize

parser = argparse.ArgumentParser()
parser.add_argument("video_path")
parser.add_argument("--filter", choices=list(FILTERS), default="fft_lowpass")
parser.add_argument("--window", type=int, default=15, help="moving_average: frames")
parser.add_argument("--sigma", type=float, default=8.0, help="gaussian: frames")
parser.add_argument("--cutoff-hz", type=float, default=1.0, help="fft_lowpass: Hz")
arguments = parser.parse_args()

parameters_by_filter = {
    "moving_average": {"window": arguments.window},
    "gaussian": {"sigma": arguments.sigma},
    "fft_lowpass": {"cutoff_hz": arguments.cutoff_hz},
}
parameters = parameters_by_filter[arguments.filter]

clip_name = os.path.splitext(os.path.basename(arguments.video_path))[0]
parameter_text = "_".join(f"{name}{value}" for name, value in parameters.items())
output_folder = "output/4_stabilized_video"
os.makedirs(output_folder, exist_ok=True)
stabilized_path = f"{output_folder}/{clip_name}_{arguments.filter}_{parameter_text}.mp4"
comparison_path = stabilized_path.replace(".mp4", "_comparison.mp4")

result = stabilize(arguments.video_path, stabilized_path, arguments.filter, parameters)
side_by_side(arguments.video_path, stabilized_path, comparison_path)

print(f"zoom: {result['zoom']:.3f}  (kept {100 / result['zoom']:.0f}% of the frame)")
print("saved", stabilized_path)
print("saved", comparison_path)
