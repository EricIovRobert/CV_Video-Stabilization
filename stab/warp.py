"""Move frames to cancel shake. Path/correction columns: [x (px), y (px), angle (rad, clockwise +)]."""
import warnings

import cv2
import numpy as np


def corrections(raw_path: np.ndarray, smooth_path: np.ndarray) -> np.ndarray:
    """How far to move each frame so it lands on the smooth path."""
    return smooth_path - raw_path


def _warp_matrix(width: int, height: int, dx: float, dy: float, angle: float, zoom: float):
    """2x3 matrix: rotate and zoom about the image center, then shift by (dx, dy)."""
    center = (width / 2, height / 2)
    # OpenCV positive angle = counterclockwise; ours = clockwise
    matrix = cv2.getRotationMatrix2D(center, -np.degrees(angle), zoom)
    matrix[0, 2] += dx
    matrix[1, 2] += dy
    return matrix


def warp_frame(frame: np.ndarray, dx: float, dy: float, angle: float, zoom: float) -> np.ndarray:
    height, width = frame.shape[:2]
    matrix = _warp_matrix(width, height, dx, dy, angle, zoom)
    # BORDER_REPLICATE: fill empty borders with edge pixels instead of black
    return cv2.warpAffine(frame, matrix, (width, height), borderMode=cv2.BORDER_REPLICATE)


def auto_zoom(correction_path: np.ndarray, width: int, height: int, cap: float = 1.3) -> float:
    """Smallest zoom (>= 1) that hides the empty borders in every frame, capped at `cap`."""
    center = np.array([width / 2, height / 2])
    corners = np.array([[0, 0], [width, 0], [0, height], [width, height]], dtype=np.float64)
    needed_zoom = 1.0
    for dx, dy, angle in correction_path:
        matrix = _warp_matrix(width, height, dx, dy, angle, zoom=1.0)
        # Where each output corner comes from in the source frame (at zoom 1)
        source_corners = cv2.transform(corners[None], cv2.invertAffineTransform(matrix))[0]
        offset_from_center = np.abs(source_corners - center)
        # Zoom = how far out the farthest corner reaches, relative to half the frame
        needed_zoom = max(needed_zoom, (offset_from_center / center).max())

    if needed_zoom > cap:
        warnings.warn(f"zoom {needed_zoom:.2f} needed, capped at {cap}; borders will show")
        return cap
    return float(needed_zoom)
