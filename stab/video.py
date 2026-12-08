"""Video input/output. Frames are BGR uint8 numpy arrays (OpenCV convention)."""
import os
from typing import Iterable, Iterator

import cv2
import numpy as np


def _check_exists(path: str) -> None:
    if not os.path.exists(path):
        raise FileNotFoundError(path)


def _round_to_even(value: float) -> int:
    """Nearest even integer (mp4 needs even sizes)."""
    return max(2, int(round(value / 2)) * 2)


def video_info(path: str) -> dict:
    """Return fps, width, height, n_frames of the video file."""
    _check_exists(path)
    capture = cv2.VideoCapture(path)
    try:
        return {
            "fps": capture.get(cv2.CAP_PROP_FPS),
            "width": int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "height": int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "n_frames": int(capture.get(cv2.CAP_PROP_FRAME_COUNT)),
        }
    finally:
        capture.release()


def read_frames(path: str, max_width: int = 720) -> Iterator[np.ndarray]:
    """Yield frames, downscaled to width <= max_width."""
    _check_exists(path)
    capture = cv2.VideoCapture(path)
    try:
        target_size = None
        while True:
            frame_was_read, frame = capture.read()
            if not frame_was_read:
                break
            if target_size is None:  # size computed once, from the first frame
                height, width = frame.shape[:2]
                if width > max_width:  # downscale: fewer pixels = faster tracking
                    scale = max_width / width
                    target_size = (
                        _round_to_even(width * scale),
                        _round_to_even(height * scale),
                    )
                else:
                    target_size = (width, height)
            if (frame.shape[1], frame.shape[0]) != target_size:
                # INTER_AREA: averages pixels, best quality when shrinking
                frame = cv2.resize(frame, target_size, interpolation=cv2.INTER_AREA)
            yield frame
    finally:
        capture.release()


def write_video(path: str, frames: Iterable[np.ndarray], fps: float, codec: str = "mp4v") -> None:
    """Write frames to mp4. Size from first frame. codec "avc1" (H.264) plays in browsers."""
    writer = None
    try:
        for frame in frames:
            if writer is None:
                height, width = frame.shape[:2]
                writer = cv2.VideoWriter(
                    path, cv2.VideoWriter_fourcc(*codec), fps, (width, height)
                )
            writer.write(frame)
    finally:
        if writer is not None:
            writer.release()
