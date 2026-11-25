import cv2
import numpy as np
import pytest

from stab.tracking import estimate_motion
from stab.warp import auto_zoom, corrections, warp_frame


def to_gray(frame):
    return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)


def test_corrections_is_smooth_minus_raw():
    raw_path = np.array([[0.0, 0.0, 0.0], [107.0, 5.0, 0.2], [210.0, -3.0, 0.1]])
    smooth_path = np.array([[0.0, 0.0, 0.0], [100.0, 2.0, 0.1], [200.0, 0.0, 0.1]])

    result = corrections(raw_path, smooth_path)

    assert result.shape == (3, 3)
    np.testing.assert_allclose(result[1], [-7.0, -3.0, -0.1])
    np.testing.assert_allclose(result[2], [-10.0, 3.0, 0.0])


def test_warp_frame_moves_content_by_given_motion(textured_frame):
    # Measuring the motion of a warped frame must give back the warp values
    angle = np.deg2rad(1.0)
    warped = warp_frame(textured_frame, dx=5.0, dy=-3.0, angle=angle, zoom=1.0)

    dx, dy, measured_angle, scale, _ = estimate_motion(
        to_gray(textured_frame), to_gray(warped)
    )

    assert dx == pytest.approx(5.0, abs=0.3)
    assert dy == pytest.approx(-3.0, abs=0.3)
    assert measured_angle == pytest.approx(angle, abs=0.002)
    assert scale == pytest.approx(1.0, abs=0.01)


def test_warp_frame_zoom(textured_frame):
    warped = warp_frame(textured_frame, dx=0, dy=0, angle=0, zoom=1.2)
    *_, scale, _ = estimate_motion(to_gray(textured_frame), to_gray(warped))
    assert scale == pytest.approx(1.2, abs=0.01)


def test_auto_zoom_without_corrections_is_one():
    assert auto_zoom(np.zeros((10, 3)), width=640, height=480) == pytest.approx(1.0)


def test_auto_zoom_for_horizontal_shift():
    # Shift of 30 px on a 640 px wide frame: (320 + 30) / 320
    shifted = np.zeros((5, 3))
    shifted[2, 0] = 30.0
    assert auto_zoom(shifted, width=640, height=480) == pytest.approx(350 / 320)


def test_auto_zoom_is_capped_and_warns():
    huge = np.zeros((5, 3))
    huge[2, 0] = 300.0
    with pytest.warns(UserWarning):
        zoom = auto_zoom(huge, width=640, height=480, cap=1.3)
    assert zoom == 1.3
