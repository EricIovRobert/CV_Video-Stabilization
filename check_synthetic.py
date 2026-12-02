"""Usage: python check_synthetic.py data/clip.mov [--amp-px 4] [--seed 0]
Adds a known shake to the clip, tracks the shaken video, and compares the recovered shake with the true one."""
import argparse
import os

import matplotlib.pyplot as plt
import numpy as np

from stab.synth import shake_and_recover

parser = argparse.ArgumentParser()
parser.add_argument("video_path")
parser.add_argument("--amp-px", type=float, default=4.0)
parser.add_argument("--seed", type=int, default=0)
arguments = parser.parse_args()

clip_name = os.path.splitext(os.path.basename(arguments.video_path))[0]
output_folder = "output/5_synthetic_shake"
os.makedirs(output_folder, exist_ok=True)
shaken_path = f"{output_folder}/{clip_name}_shaken_amp{arguments.amp_px}_seed{arguments.seed}.mp4"

result = shake_and_recover(arguments.video_path, shaken_path, arguments.amp_px, max_rot_deg=1.5, seed=arguments.seed)
shake, recovered_shake = result["shake"], result["recovered"]

print(f"{clip_name}: {len(shake)} frames, true shake up to {arguments.amp_px} px")
print(f"recovery error x,y: {result['error_xy_px']:.2f} px   angle: {np.degrees(result['error_angle_rad']):.3f} deg")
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
