"""Usage: python show_video_io.py data/clip.mov  -> prints video info, saves first frame as processed"""
import os
import sys

import cv2

from stab.video import read_frames, video_info

video_path = sys.argv[1]
clip_name = os.path.splitext(os.path.basename(video_path))[0]

info = video_info(video_path)
print(f"{clip_name} original: {info['width']}x{info['height']}, {info['fps']} fps, {info['n_frames']} frames")

first_frame = next(read_frames(video_path, max_width=720))
height, width = first_frame.shape[:2]
print(f"{clip_name} processed: {width}x{height}")

output_folder = "output/1_video_input_output"
os.makedirs(output_folder, exist_ok=True)
output_path = f"{output_folder}/{clip_name}_first_frame_{width}x{height}.png"
cv2.imwrite(output_path, first_frame)
print("saved", output_path)
