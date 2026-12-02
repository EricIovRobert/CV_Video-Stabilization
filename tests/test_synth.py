import numpy as np
import pytest

from stab.synth import apply_shake, generate_shake, trajectory_rmse
from stab.tracking import track_video
from stab.trajectory import to_trajectory

FRAMES_PER_SECOND = 30.0


def test_shake_is_deterministic_for_seed():
    first = generate_shake(200, FRAMES_PER_SECOND, seed=7)
    second = generate_shake(200, FRAMES_PER_SECOND, seed=7)
    other_seed = generate_shake(200, FRAMES_PER_SECOND, seed=8)
    np.testing.assert_array_equal(first, second)
    assert not np.array_equal(first, other_seed)


def test_shake_shape_and_first_frame_is_zero():
    shake = generate_shake(200, FRAMES_PER_SECOND, seed=0)
    assert shake.shape == (200, 3)
    np.testing.assert_array_equal(shake[0], [0, 0, 0])


def test_shake_is_band_limited():
    shake = generate_shake(300, FRAMES_PER_SECOND, seed=0, band_hz=(0.5, 8.0))
    # Remove DC (constant offset), then check where the power is
    spectrum = np.fft.rfft(shake - shake.mean(axis=0), axis=0)
    frequencies = np.fft.rfftfreq(300, d=1 / FRAMES_PER_SECOND)
    power = np.abs(spectrum) ** 2
    in_band = (frequencies >= 0.5) & (frequencies <= 8.0)
    assert power[in_band].sum() / power.sum() > 0.9


def test_shake_stays_within_amplitude_and_rotation_limits():
    shake = generate_shake(300, FRAMES_PER_SECOND, seed=0, amp_px=4.0, max_rot_deg=1.5)
    assert np.abs(shake[:, :2]).max() <= 4.0 + 1e-9
    assert np.abs(shake[:, 2]).max() <= np.deg2rad(1.5) + 1e-9


def test_trajectory_rmse_ignores_constant_offset():
    truth = np.array([[0.0, 0.0], [1.0, 2.0], [3.0, 1.0]])
    assert trajectory_rmse(truth + 5.0, truth) == pytest.approx(0.0, abs=1e-12)


def test_trajectory_rmse_known_value():
    truth = np.zeros((4, 1))
    estimated = np.array([[1.0], [-1.0], [1.0], [-1.0]])  # error of 1 everywhere, mean 0
    assert trajectory_rmse(estimated, truth) == pytest.approx(1.0)


def test_apply_shake_then_tracking_recovers_the_shake(tmp_video, tmp_path):
    frame_count = 60
    shake = generate_shake(frame_count, 25.0, seed=0, amp_px=4.0, max_rot_deg=1.5)
    shaken_path = str(tmp_path / "shaken.mp4")

    apply_shake(tmp_video(frame_count), shaken_path, shake)

    recovered = to_trajectory(track_video(shaken_path, cache_dir=str(tmp_path / "cache")))
    assert trajectory_rmse(recovered[:, :2], shake[:, :2]) < 0.5  # pixels
    assert trajectory_rmse(recovered[:, 2:], shake[:, 2:]) < 0.003  # radians


def test_apply_shake_with_wrong_length_raises(tmp_video, tmp_path):
    shake = generate_shake(10, 25.0, seed=0)
    with pytest.raises(ValueError):
        apply_shake(tmp_video(20), str(tmp_path / "out.mp4"), shake)


def test_shake_and_recover_on_static_clip(tmp_video, tmp_path):
    from stab.synth import shake_and_recover

    result = shake_and_recover(
        tmp_video(60), str(tmp_path / "shaken.mp4"), amp_px=4.0, max_rot_deg=1.5, seed=0,
        cache_dir=str(tmp_path / "cache"),
    )

    assert result["shake"].shape == result["recovered"].shape == (60, 3)
    assert np.abs(result["shake"][:, :2]).max() == pytest.approx(4.0)
    assert result["error_xy_px"] < 0.5
    assert result["frame_error_xy_px"] < 0.3
    assert result["error_angle_rad"] < 0.003
    assert (tmp_path / "shaken.mp4").exists()
