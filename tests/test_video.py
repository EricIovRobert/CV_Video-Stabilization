import numpy as np
import pytest

from stab.video import read_frames, video_info, write_video


def test_roundtrip_frame_count_and_fps(tmp_video):
    path = tmp_video(10, fps=25.0)
    info = video_info(path)
    assert info["n_frames"] == 10
    assert info["fps"] == pytest.approx(25.0, abs=0.5)
    assert info["width"] == 640 and info["height"] == 480


def test_read_downscales_to_max_width(tmp_path):
    path = str(tmp_path / "big.mp4")
    frame = np.full((720, 1280, 3), 127, dtype=np.uint8)
    write_video(path, [frame] * 3, 25.0)
    frames = list(read_frames(path, max_width=640))
    assert len(frames) == 3
    assert frames[0].shape == (360, 640, 3)


def test_write_video_with_browser_codec(tmp_path):
    import cv2

    path = str(tmp_path / "browser.mp4")
    write_video(path, [np.full((480, 640, 3), 100, dtype=np.uint8)] * 5, 25.0, codec="avc1")
    capture = cv2.VideoCapture(path)
    stored_codec = int(capture.get(cv2.CAP_PROP_FOURCC)).to_bytes(4, "little").decode()
    capture.release()
    assert stored_codec.lower() in ("h264", "avc1")
    assert video_info(path)["n_frames"] == 5


def test_read_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        list(read_frames(str(tmp_path / "nope.mp4")))
