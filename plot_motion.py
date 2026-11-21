"""Usage: python plot_motion.py data/clip.mov  -> output/<clip>_trajectory.png"""
import os
import sys

import matplotlib.pyplot as plt
import numpy as np

from stab.tracking import track_video

video_path = sys.argv[1]
clip_name = os.path.splitext(os.path.basename(video_path))[0]

motion = track_video(video_path)
print(f"{clip_name}: {len(motion) + 1} frames")
print(f"mean inlier ratio: {motion[:, 4].mean():.3f}")
print(f"max |dx|, |dy| per frame (px): {np.abs(motion[:, 0]).max():.1f}, {np.abs(motion[:, 1]).max():.1f}")
print(f"max |angle| per frame (deg): {np.degrees(np.abs(motion[:, 2])).max():.2f}")

trajectory = np.cumsum(motion[:, :3], axis=0)
figure, axes = plt.subplots(3, 1, figsize=(10, 7), sharex=True)
for index, label in enumerate(["x (px)", "y (px)", "angle (rad)"]):
    axes[index].plot(trajectory[:, index])
    axes[index].set_ylabel(label)
axes[0].set_title(f"{clip_name}: camera trajectory")
axes[2].set_xlabel("frame")
figure.tight_layout()

output_folder = "output/2_camera_motion_tracking"
os.makedirs(output_folder, exist_ok=True)
output_path = f"{output_folder}/{clip_name}_trajectory.png"
figure.savefig(output_path, dpi=80)
print("saved", output_path)
plt.show()
