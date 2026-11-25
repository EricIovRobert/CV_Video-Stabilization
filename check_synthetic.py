"""Usage: python check_synthetic.py data/clip.mov [--amp-px 4] [--seed 0]
Adds a known shake to the clip, tracks the shaken video, and compares the recovered shake with the true one."""
import argparse
import os

import matplotlib.pyplot as plt
import numpy as np

from stab.synth import apply_shake, generate_shake, trajectory_rmse
from stab.tracking import track_video
from stab.trajectory import to_trajectory
from stab.video import video_info

parser = argparse.ArgumentParser()
parser.add_argument("video_path")
parser.add_argument("--amp-px", type=float, default=4.0)
parser.add_argument("--seed", type=int, default=0)
arguments = parser.parse_args()

clip_name = os.path.splitext(os.path.basename(arguments.video_path))[0]
fps = video_info(arguments.video_path)["fps"]
original_path = to_trajectory(track_video(arguments.video_path))
frame_count = len(original_path)

shake = generate_shake(frame_count, fps, seed=arguments.seed, amp_px=arguments.amp_px)

output_folder = "output/5_synthetic_shake"
os.makedirs(output_folder, exist_ok=True)
shaken_path = f"{output_folder}/{clip_name}_shaken_amp{arguments.amp_px}_seed{arguments.seed}.mp4"
apply_shake(arguments.video_path, shaken_path, shake)

# The shaken video moves like (original + shake). Subtract the original to get the shake back.
recovered_shake = to_trajectory(track_video(shaken_path)) - original_path

error_xy = trajectory_rmse(recovered_shake[:, :2], shake[:, :2])
error_angle = trajectory_rmse(recovered_shake[:, 2:], shake[:, 2:])
print(f"{clip_name}: {frame_count} frames, {fps:.1f} fps, true shake up to {arguments.amp_px} px")
print(f"recovery error x,y: {error_xy:.2f} px   angle: {np.degrees(error_angle):.3f} deg")
print("saved", shaken_path)

figure, axes = plt.subplots(3, 1, figsize=(10, 7), sharex=True)
for index, label in enumerate(["x (px)", "y (px)", "angle (rad)"]):
    axes[index].plot(shake[:, index], label="true shake")
    axes[index].plot(recovered_shake[:, index], "--", label="recovered from video")
    axes[index].set_ylabel(label)
axes[0].legend()
axes[0].set_title(f"{clip_name}: true vs recovered shake")
axes[2].set_xlabel("frame")
figure.tight_layout()
figure_path = f"{output_folder}/{clip_name}_recovery.png"
figure.savefig(figure_path, dpi=80)
print("saved", figure_path)
plt.show()
