"""Camera path from per-frame motion."""
import numpy as np


def to_trajectory(motion: np.ndarray) -> np.ndarray:
    """(N-1, 5) motion -> (N, 3) path [x, y, angle]. Frame 0 is at zero."""
    start = np.zeros((1, 3))
    return np.cumsum(np.vstack([start, motion[:, :3]]), axis=0)
