import os

import cv2
import numpy as np
import pytest

from stab.tracking import estimate_motion, track_video


def to_gray(frame):
    return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)


def test_estimate_motion_translation(textured_frame):
    # Content moves 5 px right, 3 px up
    shift_matrix = np.float32([[1, 0, 5], [0, 1, -3]])
    height, width = textured_frame.shape[:2]
    shifted_frame = cv2.warpAffine(textured_frame, shift_matrix, (width, height))

    dx, dy, angle, scale, inlier_ratio = estimate_motion(
        to_gray(textured_frame), to_gray(shifted_frame)
    )

    assert dx == pytest.approx(5, abs=0.3)
    assert dy == pytest.approx(-3, abs=0.3)
    assert angle == pytest.approx(0, abs=0.002)
    assert scale == pytest.approx(1, abs=0.01)
    assert inlier_ratio > 0.5


def test_estimate_motion_rotation_about_center(textured_frame):
    # OpenCV angle -1.5 = clockwise on screen = our +1.5
    height, width = textured_frame.shape[:2]
    rotation_matrix = cv2.getRotationMatrix2D((width / 2, height / 2), -1.5, 1.0)
    rotated_frame = cv2.warpAffine(textured_frame, rotation_matrix, (width, height))

    dx, dy, angle, scale, inlier_ratio = estimate_motion(
        to_gray(textured_frame), to_gray(rotated_frame)
    )

    assert angle == pytest.approx(np.deg2rad(1.5), abs=0.002)
    # Rotation about center is not translation
    assert dx == pytest.approx(0, abs=0.3)
    assert dy == pytest.approx(0, abs=0.3)


def test_flat_frame_returns_identity():
    flat_frame = np.full((480, 640), 128, dtype=np.uint8)
    motion = estimate_motion(flat_frame, flat_frame)
    assert motion == (0.0, 0.0, 0.0, 1.0, 0.0)
    assert not np.any(np.isnan(motion))


def test_track_video_shape_and_static_clip_has_no_motion(tmp_video, tmp_path):
    video_path = tmp_video(6)
    motion = track_video(video_path, cache_dir=str(tmp_path / "cache"))
    assert motion.shape == (5, 5)
    assert np.abs(motion[:, :3]).max() < 0.5


def test_track_video_uses_cache_on_second_call(tmp_video, tmp_path, monkeypatch):
    video_path = tmp_video(6)
    cache_dir = str(tmp_path / "cache")
    first_motion = track_video(video_path, cache_dir=cache_dir)
    assert len(os.listdir(cache_dir)) > 0

    def fail_if_video_is_read(*arguments, **keyword_arguments):
        raise AssertionError("video was read again, cache not used")

    monkeypatch.setattr("stab.tracking.read_frames", fail_if_video_is_read)
    second_motion = track_video(video_path, cache_dir=cache_dir)
    np.testing.assert_array_equal(first_motion, second_motion)
