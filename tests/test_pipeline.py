import cv2
import numpy as np
import pytest

from stab.pipeline import side_by_side, stabilize
from stab.tracking import track_video
from stab.trajectory import to_trajectory
from stab.video import read_frames, video_info, write_video


def make_shaky_clip(path, textured_frame, frame_count=40, jitter_px=4.0):
    """Static scene, every frame shifted by random jitter. Seeded."""
    random_generator = np.random.default_rng(1)
    height, width = textured_frame.shape[:2]

    def frames():
        for _ in range(frame_count):
            dx, dy = random_generator.normal(0, jitter_px, 2)
            matrix = np.float32([[1, 0, dx], [0, 1, dy]])
            yield cv2.warpAffine(
                textured_frame, matrix, (width, height), borderMode=cv2.BORDER_REPLICATE
            )

    write_video(path, frames(), 25.0)


def mean_frame_to_frame_motion(video_path, cache_dir):
    trajectory = to_trajectory(track_video(video_path, cache_dir=cache_dir))
    return np.abs(np.diff(trajectory[:, 0])).mean()


def test_stabilized_video_is_smoother(tmp_path, textured_frame):
    shaky_path = str(tmp_path / "shaky.mp4")
    stable_path = str(tmp_path / "stable.mp4")
    make_shaky_clip(shaky_path, textured_frame)

    stabilize(
        shaky_path, stable_path, "gaussian", {"sigma": 3.0}, cache_dir=str(tmp_path / "cache")
    )

    before = mean_frame_to_frame_motion(shaky_path, str(tmp_path / "cache"))
    after = mean_frame_to_frame_motion(stable_path, str(tmp_path / "cache_after"))
    assert after < 0.5 * before


def test_static_clip_stays_almost_unchanged(tmp_video, tmp_path):
    input_path = tmp_video(8)
    output_path = str(tmp_path / "out.mp4")

    result = stabilize(
        input_path, output_path, "gaussian", {"sigma": 2.0}, cache_dir=str(tmp_path / "cache")
    )

    assert result["zoom"] == pytest.approx(1.0, abs=0.01)
    original = list(read_frames(input_path))
    stabilized = list(read_frames(output_path))
    assert len(stabilized) == len(original) == 8
    assert stabilized[0].shape == original[0].shape
    difference = np.abs(stabilized[0].astype(float) - original[0].astype(float)).mean()
    assert difference < 8


def test_fft_lowpass_runs_through_pipeline(tmp_video, tmp_path):
    # fft_lowpass needs fps; pipeline must supply it
    result = stabilize(
        tmp_video(8),
        str(tmp_path / "out.mp4"),
        "fft_lowpass",
        {"cutoff_hz": 2.0},
        cache_dir=str(tmp_path / "cache"),
    )
    assert result["smooth"].shape == (8, 3)


def test_side_by_side_doubles_the_width(tmp_video, tmp_path):
    original_path = tmp_video(5)
    output_path = str(tmp_path / "both.mp4")
    side_by_side(original_path, original_path, output_path)
    info = video_info(output_path)
    assert info["width"] == 2 * 640
    assert info["height"] == 480
    assert info["n_frames"] == 5


def test_side_by_side_right_label_is_configurable(tmp_video, tmp_path):
    original_path = tmp_video(3)
    output_path = str(tmp_path / "both.mp4")
    side_by_side(original_path, original_path, output_path, right_label="shaken")
    assert video_info(output_path)["n_frames"] == 3


def test_side_by_side_handles_different_heights(tmp_path, textured_frame):
    tall_path = str(tmp_path / "tall.mp4")
    wide_path = str(tmp_path / "wide.mp4")
    write_video(tall_path, [cv2.resize(textured_frame, (360, 640))] * 3, 25.0)
    write_video(wide_path, [textured_frame] * 3, 25.0)  # 640x480
    output_path = str(tmp_path / "both.mp4")

    side_by_side(tall_path, wide_path, output_path, left_label="A", right_label="B")

    info = video_info(output_path)
    assert info["height"] == 640
    assert info["n_frames"] == 3
    assert info["width"] % 2 == 0
