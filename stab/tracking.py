"""Camera motion between frames. Motion = how content moved from previous to current frame.
dx > 0: right. dy > 0: down. angle > 0: clockwise (radians), about image center."""
import json
import os

import cv2
import numpy as np

from stab.video import read_frames, video_info

MINIMUM_TRACKED_POINTS = 10
IDENTITY_MOTION = (0.0, 0.0, 0.0, 1.0, 0.0)


def estimate_motion(previous_gray: np.ndarray, current_gray: np.ndarray):
    """Return (dx, dy, angle, scale, inlier_ratio). Identity if too few points."""
    # Shi-Tomasi: find corners (easy to follow) in the previous frame
    corners = cv2.goodFeaturesToTrack(
        previous_gray, maxCorners=400, qualityLevel=0.01, minDistance=20
    )
    # Too few corners (blank or blurry frame): assume no motion
    if corners is None or len(corners) < MINIMUM_TRACKED_POINTS:
        return IDENTITY_MOTION

    # Lucas-Kanade (pyramid): follow each corner into the current frame
    tracked_points, status, _ = cv2.calcOpticalFlowPyrLK(
        previous_gray, current_gray, corners, None
    )
    was_tracked = status.ravel() == 1
    if was_tracked.sum() < MINIMUM_TRACKED_POINTS:
        return IDENTITY_MOTION

    # RANSAC: one shift + rotation + scale most points agree with; ignores moving objects
    matrix, inlier_mask = cv2.estimateAffinePartial2D(
        corners[was_tracked],
        tracked_points[was_tracked],
        method=cv2.RANSAC,
        ransacReprojThreshold=3.0,
    )
    if matrix is None:
        return IDENTITY_MOTION

    # dx, dy = movement of image center, so rotation does not leak into translation
    height, width = previous_gray.shape[:2]
    center = np.array([width / 2, height / 2])
    moved_center = matrix[:, :2] @ center + matrix[:, 2]
    dx, dy = moved_center - center
    angle = np.arctan2(matrix[1, 0], matrix[0, 0])
    scale = np.hypot(matrix[0, 0], matrix[1, 0])
    inlier_ratio = inlier_mask.sum() / len(inlier_mask)  # share of points RANSAC agreed with
    return (float(dx), float(dy), float(angle), float(scale), float(inlier_ratio))


def track_video(path: str, cache_dir: str = "cache", max_width: int = 720) -> np.ndarray:
    """Motion for every frame pair, shape (n_frames - 1, 5). Cached in cache_dir."""
    name = os.path.splitext(os.path.basename(path))[0]
    cache_base = os.path.join(cache_dir, f"{name}.w{max_width}")
    motion_file = cache_base + ".motion.npy"
    if os.path.exists(motion_file):
        return np.load(motion_file)

    motions = []
    previous_gray = None
    for frame in read_frames(path, max_width=max_width):
        current_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if previous_gray is not None:
            motions.append(estimate_motion(previous_gray, current_gray))
        previous_gray = current_gray
    motion = np.array(motions, dtype=np.float64).reshape(-1, 5)

    os.makedirs(cache_dir, exist_ok=True)
    np.save(motion_file, motion)
    info = video_info(path)
    info["max_width"] = max_width
    with open(cache_base + ".meta.json", "w") as meta_file:
        json.dump(info, meta_file)
    return motion
