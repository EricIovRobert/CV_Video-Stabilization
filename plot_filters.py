"""Usage: python plot_filters.py data/clip.mov  -> raw camera path vs smoothed paths"""
import os
import sys

import matplotlib.pyplot as plt

from stab.filters import fft_lowpass, gaussian, moving_average
from stab.tracking import track_video
from stab.trajectory import to_trajectory
from stab.video import video_info

video_path = sys.argv[1]
clip_name = os.path.splitext(os.path.basename(video_path))[0]
fps = video_info(video_path)["fps"]

trajectory = to_trajectory(track_video(video_path))

# Change these numbers and re-run to see the effect
smoothed_paths = {
    "moving_average (window=15)": moving_average(trajectory, window=15),
    "gaussian (sigma=8)": gaussian(trajectory, sigma=8),
    "fft_lowpass (cutoff=1 Hz)": fft_lowpass(trajectory, fps=fps, cutoff_hz=1.0),
}

figure, axes = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
for index, label in enumerate(["x (px)", "y (px)", "angle (rad)"]):
    axes[index].plot(trajectory[:, index], color="lightgray", linewidth=3, label="raw")
    for name, smoothed in smoothed_paths.items():
        axes[index].plot(smoothed[:, index], label=name)
    axes[index].set_ylabel(label)
axes[0].legend(loc="best", fontsize=8)
axes[0].set_title(f"{clip_name}: raw path vs smoothed paths")
axes[2].set_xlabel("frame")
figure.tight_layout()

output_folder = "output/3_path_smoothing_filters"
os.makedirs(output_folder, exist_ok=True)
output_path = f"{output_folder}/{clip_name}_filters.png"
figure.savefig(output_path, dpi=80)
print("saved", output_path)
plt.show()
