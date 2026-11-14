import cv2
import numpy as np
import pytest


@pytest.fixture
def textured_frame():
    """480x640 BGR frame with strong texture (blurred noise + shapes). Seeded."""
    random_generator = np.random.default_rng(0)
    noise = random_generator.integers(0, 256, (480, 640, 3), dtype=np.uint8)
    frame = cv2.GaussianBlur(noise, (0, 0), 2)
    frame = cv2.normalize(frame, None, 0, 255, cv2.NORM_MINMAX)
    for _ in range(40):
        center_x = random_generator.integers(20, 620)
        center_y = random_generator.integers(20, 460)
        color = tuple(int(channel) for channel in random_generator.integers(0, 256, 3))
        radius = int(random_generator.integers(5, 25))
        cv2.circle(frame, (int(center_x), int(center_y)), radius, color, -1)
    return frame


@pytest.fixture
def tmp_video(tmp_path, textured_frame):
    """Factory: tmp_video(n_frames, fps=25) writes a static clip, returns its path."""
    from stab.video import write_video

    def make(n_frames, fps=25.0):
        path = str(tmp_path / "clip.mp4")
        write_video(path, [textured_frame] * n_frames, fps)
        return path

    return make
