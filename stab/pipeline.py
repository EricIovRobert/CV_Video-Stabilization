"""Whole stabilizer: track -> path -> smooth -> warp frames -> write video."""
import itertools

import cv2
import numpy as np

from stab.filters import FILTERS
from stab.tracking import track_video
from stab.trajectory import to_trajectory
from stab.video import read_frames, video_info, write_video
from stab.warp import auto_zoom, corrections, warp_frame


def stabilize(
    path: str,
    output_path: str,
    filter_name: str,
    parameters: dict,
    cache_dir: str = "cache",
    max_width: int = 720,
    codec: str = "mp4v",
) -> dict:
    """Write a stabilized copy of the video. Returns zoom, raw path and smooth path."""
    fps = video_info(path)["fps"]
    trajectory = to_trajectory(track_video(path, cache_dir=cache_dir, max_width=max_width))

    if filter_name == "fft_lowpass":
        parameters = {"fps": fps, **parameters}  # this filter needs fps
    smooth_path = FILTERS[filter_name](trajectory, **parameters)
    correction_path = corrections(trajectory, smooth_path)

    frames = read_frames(path, max_width=max_width)
    first_frame = next(frames)  # read one frame early, only to get the size
    height, width = first_frame.shape[:2]
    zoom = auto_zoom(correction_path, width, height)

    def stabilized_frames():
        all_frames = itertools.chain([first_frame], frames)  # put the first frame back in front
        for frame, (dx, dy, angle) in zip(all_frames, correction_path):
            yield warp_frame(frame, dx, dy, angle, zoom)

    write_video(output_path, stabilized_frames(), fps, codec=codec)
    return {"zoom": zoom, "trajectory": trajectory, "smooth": smooth_path}


def _label(frame: np.ndarray, text: str) -> np.ndarray:
    labeled = frame.copy()
    cv2.putText(labeled, text, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.3, (0, 255, 255), 3)
    return labeled


def _match_height(frame: np.ndarray, height: int) -> np.ndarray:
    """Resize to the given height, keeping the aspect ratio and an even width (mp4 needs it)."""
    if frame.shape[0] == height:
        return frame
    width = max(2, round(frame.shape[1] * height / frame.shape[0] / 2) * 2)
    return cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)


def side_by_side(
    left_path: str,
    right_path: str,
    output_path: str,
    max_width: int = 720,
    codec: str = "mp4v",
    right_label: str = "stabilized",
    left_label: str = "original",
) -> None:
    """Left video next to right video, labeled. The right video is resized to the left height."""
    fps = video_info(left_path)["fps"]
    pairs = zip(
        read_frames(left_path, max_width=max_width), read_frames(right_path, max_width=max_width)
    )
    combined = (
        np.hstack([_label(left, left_label), _label(_match_height(right, left.shape[0]), right_label)])
        for left, right in pairs
    )
    write_video(output_path, combined, fps, codec=codec)
